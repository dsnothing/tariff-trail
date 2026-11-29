"""Run actual pack nodes in order; validate the result before proposing approval."""
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
import hashlib
import math
import re
from contracts import normalize_hts
from contracts.models import (ClassificationResult, DecisionStatus as S, DocKind,
    DutyEstimate, FactSet, Gate, Method, SourceDocument)
from data.hts_table import load_table
from engine.provenance import apply
from engine.extractor import (PACKS, ExtractionUnavailable, boolean_support, extract_documents, fact_specs, grounded,
                              suspicious_spans, valid_span, valid_value)


def estimate_duty(code, table, facts):
    rate = table.effective_rate(code)
    match = re.fullmatch(r'\s*(\d+(?:\.\d+)?)%\s*', rate)
    pct = Decimal(match[1]) if match else None
    value = facts.facts.get('declared_value_usd')
    usd = (value.value if value and value.unit == 'USD' and type(value.value) in (int, float)
           and math.isfinite(value.value) and value.value >= 0 else None)
    amount = None
    if pct is not None and usd is not None:
        calculated = Decimal(str(usd)) * pct / 100
        # Bound the estimate rather than overflowing Decimal or float at extreme inputs.
        if calculated < Decimal('1e20'):
            amount = float(calculated.quantize(Decimal('.01'), rounding=ROUND_HALF_UP))
    return DutyEstimate(hts_code=code, general_rate_text=rate,
        ad_valorem_pct=float(pct) if pct is not None else None,
        specific_rate_text=rate if pct is None else None, declared_value=usd,
        estimated_amount=amount, tariff_edition=table.edition,
        notes=['General rate only. Extra duties and preferential eligibility require broker verification.'])


def classify_facts(docs: list[SourceDocument], facts: FactSet, *, case_id: str) -> ClassificationResult:
    now = datetime.now(timezone.utc)
    decisions, issues, missing = [], [], set()
    requires_review: bool = False
    pack_id, code, description, duty = None, None, None, None
    edition = 'Unavailable'
    gate = Gate.NEEDS_BROKER_REVIEW
    specs = fact_specs()
    # Copy caller-owned state: API overlays HUMAN facts before calling this seam.
    facts = facts.model_copy(deep=True)
    if facts.case_id != case_id or len({d.doc_id for d in docs}) != len(docs):
        requires_review = True
        issues.append('Case or document identifiers are inconsistent.')
    attacks = [*facts.suspicious_instructions, *suspicious_spans(docs)]
    if attacks:
        requires_review = True
        issues.append('Supplier instructions detected; broker review required.')
    if facts.conflicts:
        requires_review = True
        issues.extend(c.explanation for c in facts.conflicts if c.name in ('__extraction__', '__documents__', '__overrides__'))
        if any(c.name not in ('__extraction__', '__documents__') for c in facts.conflicts):
            issues.append('Unresolved conflicting or rejected facts require broker review.')
    for name, fact in list(facts.facts.items()):
        spec = specs.get(name)
        valid = spec is not None and name == fact.name and valid_value(fact.value, spec)
        if fact.method != Method.HUMAN:
            if fact.sources and all(valid_span(s, docs) for s in fact.sources) and not apply(fact, docs):
                facts.facts.pop(name)
                continue
            valid = valid and bool(fact.sources) and all(valid_span(s, docs) and not any(
                s.doc_id == a.doc_id and s.start < a.end and s.end > a.start for a in attacks)
                for s in fact.sources) and grounded(fact, spec)
        elif fact.sources:
            valid = valid and all(valid_span(s, docs) for s in fact.sources)
        if not valid:
            requires_review = True
            issues.append('Invalid fact or provenance: ' + name)
            facts.facts.pop(name)
        elif fact.method != Method.HUMAN and spec.type == 'bool':
            support = boolean_support(fact)
            if support:
                fact.confidence = min(fact.confidence, support)
    # Stored missing lists may predate HUMAN corrections; derive required names afresh.
    missing.update(s.name for s in specs.values() if s.required and s.name not in facts.facts)
    try:
        table = load_table(['61', '62'])
        edition = table.edition
        candidates, scopes = [], []
        for pack in PACKS:
            nodes = pack.decision_map()
            if not nodes or nodes[0].node_id != 'scope':
                raise ValueError('Invalid pack map')
            scope = pack.node_functions()[nodes[0].node_id](facts, {}, table)
            scopes.append(scope)
            if scope.status == S.DECIDED and scope.answer == 'in_scope':
                candidates.append(pack)
        if len(candidates) != 1:
            decisions = scopes
            if len(candidates) > 1:
                issues.append('Multiple packs accepted the product.')
            elif any(d.status == S.CONFLICT for d in scopes):
                issues.append('Pack scope is conflicting.')
            elif not issues and all(d.status == S.OUT_OF_SCOPE for d in scopes):
                gate = Gate.OUT_OF_SCOPE
            elif not issues:
                gate = Gate.NEEDS_SUPPLIER_INFO
            issues.extend(r for d in scopes for r in d.reasons)
        else:
            pack = candidates[0]
            pack_id = pack.pack_id
            prior = {}
            nodes = pack.decision_map()
            functions = pack.node_functions()
            if len({n.node_id for n in nodes}) != len(nodes):
                raise ValueError('Duplicate node')
            for spec in nodes:
                if any(n not in prior for n in spec.depends_on_nodes):
                    raise ValueError('Invalid node order')
                decision = functions[spec.node_id](facts, prior, table)
                if decision.node_id != spec.node_id or decision.answer not in [*spec.answers, 'UNKNOWN']:
                    raise ValueError('Invalid typed node answer')
                if decision.status == S.DECIDED:
                    if decision.answer == 'UNKNOWN' or any(prior[n].status != S.DECIDED for n in spec.depends_on_nodes):
                        requires_review = True
                        issues.append('Incomplete decision: ' + spec.node_id)
                    if decision.confidence < spec.min_confidence:
                        requires_review = True
                        issues.append('Low decision confidence: ' + spec.node_id)
                    if decision.method == Method.RULE and (not decision.legal_refs or any(
                        not r.excerpt.strip() or 'TODO' in r.excerpt for r in decision.legal_refs)):
                        requires_review = True
                        issues.append('Unverified legal basis: ' + spec.node_id)
                    for name in decision.facts_used:
                        fact = facts.facts.get(name)
                        if fact is not None and fact.confidence < spec.min_confidence:
                            requires_review = True
                            issues.append('Low fact confidence: ' + name)
                elif decision.status == S.CONFLICT:
                    requires_review = True
                    issues.append('Conflicting decision: ' + spec.node_id)
                elif decision.status == S.NEEDS_INFO:
                    for reason in decision.reasons:
                        if reason.startswith('Required fact: '):
                            missing.add(reason.removeprefix('Required fact: '))
                        elif reason.startswith('Missing or unsupported facts: '):
                            missing.update(reason.removeprefix('Missing or unsupported facts: ').split(', '))
                prior[spec.node_id] = decision
                decisions.append(decision)
            code, final_reasons = pack.final_code(facts, prior, table)
            issues.extend(final_reasons if code is None else [])
            incomplete = any(d.status != S.DECIDED or d.answer == 'UNKNOWN' for d in decisions)
            # Missing facts are supplier holds unless a conflict/validation problem needs review.
            if missing and not requires_review:
                gate = Gate.NEEDS_SUPPLIER_INFO
            elif requires_review or incomplete or code is None:
                gate = Gate.NEEDS_BROKER_REVIEW
            else:
                gate = Gate.READY_FOR_APPROVAL
            if code is not None:
                if not re.fullmatch(r'\d{4}\.\d{2}\.\d{4}', code):
                    raise ValueError('Invalid final code')
                code = normalize_hts(code)
                row = table.get(code)
                if row is None or row.htsno != code or code[:2] not in pack.chapters or incomplete:
                    raise ValueError('Invalid final code or incomplete decisions')
                description = ' / '.join(table.lineage(code))
                duty = estimate_duty(code, table, facts)
            elif gate == Gate.READY_FOR_APPROVAL:
                gate = Gate.NEEDS_BROKER_REVIEW
    except Exception:
        code, description, duty = None, None, None
        gate = Gate.NEEDS_BROKER_REVIEW
        issues.append('Pack or tariff validation failed; broker review required.')
    if gate != Gate.READY_FOR_APPROVAL:
        code, description, duty = None, None, None
    confidence = min((d.confidence for d in decisions if d.status == S.DECIDED), default=0)
    return ClassificationResult(case_id=case_id, pack_id=pack_id, hts_code=code,
        hts_description=description, tariff_edition=edition, decisions=decisions, duty=duty,
        overall_confidence=confidence, gate=gate,
        gate_reasons=list(dict.fromkeys(issues)) or ['Candidate only; broker approval required.'],
        missing_facts=sorted(missing), created_at=now)


def classify_documents(docs: list[SourceDocument], *, case_id: str) -> ClassificationResult:
    return classify_facts(docs, extract_documents(docs, case_id=case_id), case_id=case_id)


def classify_text(text: str, *, case_id: str, strict_extraction: bool = False) -> ClassificationResult:
    try:
        doc = SourceDocument(doc_id=case_id + ':text', kind=DocKind.SUPPLIER_SPEC,
            text=text, sha256=hashlib.sha256(text.encode()).hexdigest(), received_at=datetime.now(timezone.utc))
    except Exception:
        if strict_extraction:
            raise ExtractionUnavailable('Source document could not be prepared for extraction.') from None
        raise
    if not strict_extraction:
        return classify_documents([doc], case_id=case_id)
    facts = extract_documents([doc], case_id=case_id)
    failures = [c.explanation for c in facts.conflicts if c.name in ('__extraction__', '__documents__')]
    if failures:
        raise ExtractionUnavailable(' '.join(failures)) from None
    return classify_facts([doc], facts, case_id=case_id)
