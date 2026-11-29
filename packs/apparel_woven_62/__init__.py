"""Deterministic Chapter 62 rules; unsupported or unproved branches stay on hold."""
from __future__ import annotations

import math
import re
from pathlib import Path

from contracts import normalize_hts
from contracts.models import (TEXTILE_FACTS, DecisionNodeSpec, DecisionResult,
    DecisionStatus as S, FactSet, FactSpec, LegalRef, Method)
from packs._textile_common.rules import chief_fibre, wearer_rule, FIBRE_GROUP

NOTES = Path(__file__).resolve().parents[2] / 'data' / 'raw' / 'notes'
EXTRA_BOOL = {
    'coated_or_laminated': 'Whether the fabric is coated, impregnated or laminated.',
    'pockets_below_waist': 'Pockets below the waist.',
    'bottom_tightening': 'Ribbed waistband or other means of tightening at the bottom.',
    'sleeveless': 'Whether the garment has no sleeves.',
    'certified_hand_loomed': 'Certified hand-loomed and folklore status, not merely handmade.',
    'compact_yarns': 'Compact yarns satisfying the statistical descriptions in the table.',
    'multicolor_yarns': 'Two or more colors in warp and/or filling (not merely a print).',
    'corduroy': 'Whether the fabric is corduroy.',
    'blue_denim': 'Whether the fabric satisfies the blue denim description.',
    'dress_shirt': 'Whether this is a dress shirt.',
    'napped': 'Whether the fabric is napped.',
    'medical_use': 'Designed for hospitals, clinics, laboratories or contaminated areas.',
    'recreational_performance_outerwear': 'Meets Chapter 62 Additional US Note 3, with supporting records.',
    'qualifying_down': 'Meets the down/waterfowl plumage weight thresholds printed in the tariff line.',
    'insulated': 'Insulated for cold weather protection as legally defined.',
    'playsuit_part': 'Imported as part of a playsuit.',
    'lace_net_embroidery': 'Contains lace, net or embroidery.',
}


class Hold(Exception):
    def __init__(self, names, conflict=False):
        self.names = list(names)
        self.conflict = conflict


class Evidence:
    def __init__(self, facts):
        self.facts = facts
        self.used = set()

    def get(self, name, required=False):
        self.used.add(name)
        if any(c.name == name for c in self.facts.conflicts):
            raise Hold([name], True)
        fact = self.facts.facts.get(name)
        value = fact.value if fact else None
        if required and (value is None or value == 'unknown'):
            raise Hold([name])
        return value

    def boolean(self, name):
        value = self.get(name, True)
        if not isinstance(value, bool):
            raise Hold([name])
        return value

    def composition(self):
        value = self.get('fibre_composition', True)
        if not isinstance(value, dict) or any(not math.isfinite(v) or v < 0 or v > 100 for v in value.values()):
            raise Hold(['fibre_composition'])
        result = chief_fibre(value)
        # Threshold branches need a complete composition, not a rounded partial total.
        if result.group is None or abs(sum(value.values()) - 100) > .01:
            raise Hold(['fibre_composition'])
        return value, result


def legal(table, kind='chapter'):
    filename = 'section_xi.txt' if kind in {'fibre', 'fibre_materials'} else 'ch62.txt'
    path = NOTES / filename
    starts = {
        'chapter': '1. This chapter applies only',
        'wearer': '9.',
        'baby': '5.',
        'precedence': '6.',
        'suit': '3. For the purposes',
        'fibre_materials': '(A) Goods classifiable',
        'shirt': '4. Headings 6205',
        'scarf': '8.',
        'fibre': '(A) Products of chapters 56 to 63',
    }
    text = path.read_text(encoding='utf-8') if path.exists() else ''
    excerpt = next((line.strip() for line in text.splitlines() if line.startswith(starts[kind])),
                   'TODO: verify against data/raw/notes')
    blocks = {'baby': ('5.', '6.'), 'suit': ('3. For the purposes', '4. Headings'),
              'fibre_materials': ('(A) Goods classifiable', '3.'),
              'fibre': ('(A) Products of chapters 56 to 63', 'Additional U.S. Notes')}
    if kind in blocks:
        start, end = blocks[kind]
        lines = text.splitlines()
        first = next((i for i, line in enumerate(lines) if line.startswith(start)), None)
        last = next((i for i, line in enumerate(lines) if first is not None and i > first and line.startswith(end)), None)
        excerpt = '\n'.join(lines[first:last]) if first is not None and last is not None else 'TODO: verify against data/raw/notes'
    if kind == 'wearer' and excerpt != 'TODO: verify against data/raw/notes':
        default = next((line for line in text.splitlines() if line.startswith('Garments which cannot')), '')
        excerpt += '\n' + default
    return LegalRef(source=f'HTSUS {filename}: {kind}', edition=table.edition,
                    excerpt=excerpt, url='https://hts.usitc.gov/')


def result(node, table, ev, answer='UNKNOWN', status=S.DECIDED, reasons=None, kind='chapter', alternatives=None, refs=None, confidence=.95):
    refs = [legal(table, kind), *(refs or [])]
    if any(r.excerpt.startswith('TODO') for r in refs):
        confidence = min(confidence, .4)
        reasons = [*(reasons or []), 'BLOCKER: legal excerpt pending verification in data/raw/notes.']
    return DecisionResult(node_id=node, answer=answer, confidence=confidence if status == S.DECIDED else 0,
        method=Method.RULE, status=status, reasons=reasons or [f'Official table supports {answer}.'],
        facts_used=sorted(ev.used), legal_refs=refs, alternatives=alternatives or {})


def guarded(node, facts, previous, table, fn, deps=(), kind='chapter'):
    ev = Evidence(facts)
    if any(previous.get(d) is None or previous[d].status != S.DECIDED or
           (d == 'scope' and previous[d].confidence < .7) for d in deps):
        return result(node, table, ev, status=S.SKIPPED, reasons=['An earlier decision is unresolved.'], kind=kind)
    try:
        return fn(ev)
    except Hold as hold:
        return result(node, table, ev, status=S.CONFLICT if hold.conflict else S.NEEDS_INFO,
                      reasons=[('Conflicting facts: ' if hold.conflict else 'Missing or unsupported facts: ') + ', '.join(hold.names)], kind=kind)


def scope(facts, prev, table):
    def run(ev):
        construction = ev.get('fabric_construction', True)
        if construction == 'knit':
            return result('scope', table, ev, 'out_of_scope', S.OUT_OF_SCOPE, ['knit: belongs to Chapter 61'])
        category = str(ev.get('garment_category', True)).lower()
        if category in {'shoes', 'boots', 'hat', 'bag', 'fabric yardage'}:
            return result('scope', table, ev, 'out_of_scope', S.OUT_OF_SCOPE, ['Not Chapter 62 apparel or clothing accessories.'])
        if construction == 'nonwoven':
            return result('scope', table, ev, 'in_scope', reasons=['Nonwoven or coated/laminated fabric: broker must check 6210 and other chapters.'], confidence=.4, kind='precedence')
        if construction != 'woven':
            raise Hold(['fabric_construction'])
        return result('scope', table, ev, 'in_scope')
    return guarded('scope', facts, prev, table, run)


def wearer(facts, prev, table):
    def run(ev):
        size = ev.get('body_height_cm')
        if size is not None and (not isinstance(size, (int, float)) or not math.isfinite(size) or size <= 0):
            raise Hold(['body_height_cm'])
        if size is not None and size > 86 and ev.get('intended_wearer') == 'infant':
            return result('wearer', table, ev, status=S.CONFLICT,
                reasons=['Infant label conflicts with body height above the 86 cm babies boundary.'], kind='baby')
        outcome = wearer_rule(ev.get('intended_wearer'), ev.get('front_closure'), size is not None and size <= 86)
        if outcome.conflict:
            return result('wearer', table, ev, status=S.CONFLICT, reasons=outcome.reasons, kind='wearer')
        return result('wearer', table, ev, outcome.answer, reasons=outcome.reasons, kind='wearer', confidence=outcome.confidence,
                      refs=[legal(table, 'baby')] if outcome.answer == 'babies' else [])
    return guarded('wearer', facts, prev, table, run, ('scope',), 'wearer')


def garment_heading(facts, prev, table):
    def run(ev):
        cat = str(ev.get('garment_category', True)).lower().strip()
        male = prev['wearer'].answer == 'men_or_boys'
        if prev['wearer'].answer == 'babies':
            h = '6209'
        elif re.search(r'\b(suit|ensemble|set)\b', cat):
            return result('garment_heading', table, ev, reasons=['Sets, suits and ensembles require broker review of Chapter 62 Note 3.'], confidence=.4, kind='suit')
        elif re.search(r'\b(shirt|blouse|shirt-blouse)\b', cat):
            excluded = ev.boolean('pockets_below_waist')
            if not excluded:
                excluded = ev.boolean('bottom_tightening')
            if male and not excluded:
                excluded = ev.boolean('sleeveless') or excluded
            h = '6211' if excluded else ('6205' if male else '6206')
        elif re.search(r'\b(trousers|pants|jeans|breeches|shorts|overalls|dress|skirt|blazer)\b', cat):
            h = '6203' if male else '6204'
            if male and re.search(r'\b(skirt)\b', cat):
                raise Hold(['garment_category'])
        elif re.search(r'\b(coat|overcoat|anorak|windbreaker|jacket)\b', cat):
            h = '6201' if male else '6202'
        elif re.search(r'\b(underpants|briefs|nightshirt|pajamas|pyjamas|bathrobe|dressing gown|slip|petticoat|panties)\b', cat):
            h = '6207' if male else '6208'
        else:
            h = next((h for term,h in [('brassiere','6212'),('bra','6212'),('corset','6212'),('girdle','6212'),
                ('handkerchief','6213'),('scarf','6214'),('shawl','6214'),('tie','6215'),('gloves','6216'),('glove','6216'),('mitten','6216'),
                ('belt','6217'),('swimwear','6211'),('tracksuit','6211'),('jumpsuit','6211'),('vest','6211')]
                if re.search(r'\b' + term + r'\b', cat)), None)
            if h is None:
                raise Hold(['garment_category'])
        # Note 6 gives 6210 priority for garments, except measured babies (Note 5).
        # Accessories do not fall under the 6210 garment heading. No absent fact is False.
        if int(h) <= 6212:
            height = ev.get('body_height_cm') if h == '6209' else None
            if not (h == '6209' and height is not None and height <= 86):
                if ev.boolean('coated_or_laminated'):
                    return result('garment_heading', table, ev, reasons=[
                        'Coated/laminated garment: broker must check 6210 and other chapters; '
                        'the coating flag alone does not establish the fabric heading.'],
                        confidence=.4, kind='precedence', refs=[legal(table, 'baby')] if h == '6209' else [])
        if h in {'6213','6214'}:
            side = ev.get('max_side_cm', True)
            if not isinstance(side, (int,float)) or not math.isfinite(side) or side <= 0:
                raise Hold(['max_side_cm'])
            if h == '6213':
                h = '6214' if side > 60 else '6213'
            else:
                square = ev.boolean('square_or_approximately_square')
                h = '6213' if square and side <= 60 else '6214'
        ref = LegalRef(source=f'HTSUS heading {h}', edition=table.edition,
                       excerpt=table.get(h).description if table.get(h) else table.lineage(table.children(h)[0].htsno)[0], url='https://hts.usitc.gov/')
        return result('garment_heading', table, ev, h, refs=[ref, legal(table, 'shirt')] if h in {'6205','6206','6211'} else [ref, legal(table, 'scarf')] if h in {'6213','6214'} else [ref, legal(table, 'baby'), legal(table, 'precedence')] if h == '6209' else [ref])
    return guarded('garment_heading', facts, prev, table, run, ('scope','wearer'), 'precedence')


def fibre(facts, prev, table):
    def run(ev):
        _, outcome = ev.composition()
        return result('fibre', table, ev, outcome.group, reasons=outcome.reasons, kind='fibre', refs=[legal(table, 'fibre_materials')])
    return guarded('fibre', facts, prev, table, run, ('scope',), 'fibre')


def predicate(label, ev):
    """Evaluate a named sibling. Unknown predicates hold instead of choosing Other."""
    s = re.sub(r'\s+', ' ', label.lower()).strip(' :')
    s = re.sub(r'\s*\(\d+\)\s*$', '', s).strip(' :')
    cat = str(ev.get('garment_category', True)).lower()
    groups = {'of cotton':'cotton','of wool or fine animal hair':'wool','of man-made fibers':'man_made',
              'of silk or silk waste':'silk','of silk':'silk'}
    if s in groups:
        return ev.composition()[1].group == groups[s]
    if s in {'of synthetic fibers','of artificial fibers'}:
        comp, outcome = ev.composition()
        if outcome.group != 'man_made':
            return False
        shares = {g:sum(v for k,v in comp.items() if FIBRE_GROUP.get(k.lower().strip()) == g) for g in ['synthetic','artificial']}
        if shares['synthetic'] == shares['artificial']:
            raise Hold(['man_made_fibre_subtype'])
        return max(shares, key=shares.get) == ('synthetic' if 'synthetic' in s else 'artificial')
    if s == 'of other textile materials':
        # This is a residual sibling handled by the walker.
        raise Hold(['fibre_composition'])
    threshold = re.fullmatch(r'containing (\d+) percent or more by weight of (flax fibers|wool or fine animal hair|silk or silk waste)', s)
    if threshold:
        comp,_ = ev.composition()
        material = threshold[2]
        pct = sum(v for k,v in comp.items() if (k.lower().strip() in {'flax','linen'} if material == 'flax fibers'
                  else FIBRE_GROUP.get(k.lower().strip()) == ('wool' if material.startswith('wool') else 'silk')))
        return pct >= float(threshold[1])
    flags = {
        'certified hand-loomed and folklore products':'certified_hand_loomed',
        'corduroy':'corduroy','blue denim':'blue_denim','dress shirts':'dress_shirt','dress':'dress_shirt',
        'with two or more colors in the warp and/or the filling':'multicolor_yarns',
        'with two or more colors in the warp and/or filling':'multicolor_yarns',
        'napped':'napped','recreational performance outerwear':'recreational_performance_outerwear',
        'designed for use in hospitals, clinics, laboratories or contaminated areas':'medical_use',
        'imported as parts of playsuits':'playsuit_part','containing lace, net or embroidery':'lace_net_embroidery',
    }
    if s in flags:
        return ev.boolean(flags[s])
    if s.startswith('containing compact yarns'):
        return ev.boolean('compact_yarns')
    if s.startswith('containing 15 percent'):
        return ev.boolean('qualifying_down')
    if s.startswith('insulated'):
        return ev.boolean('insulated')
    if s in {"men's", "boys'", "women's", "girls'"}:
        stated = ev.get('intended_wearer')
        if stated in {'men','boys','women','girls'}:
            return stated == {"men's": 'men', "boys'": 'boys', "women's": 'women', "girls'": 'girls'}[s]
        age = ev.get('age_group', True)
        if age not in {'adult','child'}:
            raise Hold(['age_group'])
        return (s in {"men's", "women's"}) == (age == 'adult')
    categories = {
        'suits':r'\bsuit\b', 'ensembles':r'\bensemble\b',
        'suit-type jackets and blazers':r'\bblazer\b',
        'dresses':r'\bdress\b','skirts and divided skirts':r'\bskirt\b',
        'trousers, bib and brace overalls, breeches and shorts':r'\b(trousers|pants|jeans|overalls|breeches|shorts)\b',
        'trousers, breeches and shorts':r'\b(trousers|pants|jeans|breeches|shorts)\b',
        'trousers and breeches':r'\b(trousers|pants|jeans|breeches)\b',
        'bib and brace overalls':r'\boveralls\b','shorts':r'\bshorts\b',
        'brassieres':r'\b(bra|brassiere)\b','corsets':r'\bcorset\b','girdles and panty-girdles':r'\bgirdle\b',
        'underpants and briefs':r'\b(underpants|briefs)\b','nightshirts and pajamas':r'\b(nightshirt|pajamas|pyjamas)\b',
        'slips and petticoats':r'\b(slip|petticoat)\b','briefs and panties':r'\b(briefs|panties)\b',
        'nightdresses and pajamas':r'\b(nightdress|pajamas|pyjamas)\b',
        'swimwear':r'\bswimwear\b','ski-suits':r'\bski-suit\b',
        'accessories':r'\b(belt|accessory|headband)\b', 'parts':r'\b(part|parts|panel|panels)\b',
    }
    if s in {"men's or boys'", "women's or girls'", "other garments, men's or boys'", "other garments, women's or girls'"}:
        if s.startswith('other garments') and re.search(r'\b(swimwear|ski-suit)\b',cat):
            return False
        outcome = wearer_rule(ev.get('intended_wearer'), ev.get('front_closure'))
        if outcome.conflict:
            raise Hold(['intended_wearer', 'front_closure'], True)
        return outcome.answer == ('men_or_boys' if "men's" in s and "women's" not in s else 'women_or_girls')
    if s in categories:
        return bool(re.search(categories[s], cat))
    if re.match(r"(men|boys|women|girls)'s? (trousers|shorts)", s):
        person = s.split()[0]
        return predicate(person, ev) and bool(re.search(r'\b(shorts)\b' if 'shorts' in s else r'\b(trousers|pants|jeans|breeches)\b',cat))
    raise Hold(['table_branch: ' + label])


def walk(facts, prev, table, node, stop_six):
    def run(ev):
        heading = prev['garment_heading'].answer
        rows = table.children(heading)
        paths = {r.htsno:table.lineage(r.htsno)[1:] for r in rows}
        candidates = list(paths)
        depth = 0
        while candidates:
            prefixes = {normalize_hts(re.sub(r'\D','',c)[:6]) for c in candidates}
            if stop_six and len(prefixes) == 1:
                answer = next(iter(prefixes))
                break
            if not stop_six:
                candidates = [c for c in candidates if c.startswith(prev['subheading'].answer)]
                if not candidates:
                    raise Hold(['tariff_table'])
            # A sole descendant still requires all its named path conditions to be proved.
            if all(depth >= len(paths[c]) for c in candidates):
                if len(candidates) != 1:
                    raise Hold(['statistical_line'])
                answer = candidates[0]
                break
            branches = {}
            for c in candidates:
                if depth >= len(paths[c]):
                    raise Hold(['statistical_line'])
                branches.setdefault(paths[c][depth], []).append(c)
            named, residual = {}, {}
            for label, codes in branches.items():
                simple = re.sub(r'\s*\(\d+\)\s*$', '', label.lower()).strip(' :')
                (residual if simple in {'other','of other textile materials'} else named)[label] = codes
            selected, missing = [], []
            for label, codes in named.items():
                try:
                    if predicate(label, ev):
                        selected.append(codes)
                except Hold as hold:
                    if hold.conflict:
                        raise
                    missing.extend(hold.names)
            if missing:
                alternatives = {c:1/len(candidates) for c in candidates}
                return result(node, table, ev, status=S.NEEDS_INFO,
                    reasons=['Missing or unsupported facts: ' + ', '.join(sorted(set(missing)))], alternatives=alternatives)
            if len(selected) == 1:
                candidates = selected[0]
            elif not selected and len(residual) == 1:
                candidates = next(iter(residual.values()))
            else:
                raise Hold(['table_branch: ' + ' / '.join(branches)])
            depth += 1
        else:
            raise Hold(['tariff_table'])
        row = table.get(answer)
        refs = [LegalRef(source=f'HTSUS {answer}',edition=table.edition,
            excerpt=' | '.join(table.lineage(answer)) if row else ' | '.join(table.lineage(candidates[0])[:depth+1]),
            url='https://hts.usitc.gov/')]
        return result(node,table,ev,answer,refs=refs)
    deps = ('scope','wearer','garment_heading','fibre') + (() if stop_six else ('subheading',))
    return guarded(node,facts,prev,table,run,deps)


class WovenPack:
    pack_id = 'apparel_woven_62'
    title = 'Woven clothing and accessories (HTSUS Chapter 62)'
    chapters = ['62']

    def fact_specs(self):
        return [*TEXTILE_FACTS, *(FactSpec(name=k,type='bool',description=v) for k,v in EXTRA_BOOL.items()),
            FactSpec(name='body_height_cm',type='number',unit='cm',description='Maximum body height of intended child wearer; babies do not exceed 86 cm.'),
            FactSpec(name='max_side_cm',type='number',unit='cm',description='Longest side of scarf or handkerchief.'),
            FactSpec(name='square_or_approximately_square',type='bool',description='Whether scarf is square or approximately square.'),
            FactSpec(name='age_group',type='enum',allowed_values=['adult','child'],description='Adult versus child statistical line; do not infer from legal sex default.')]

    def decision_map(self):
        from data.hts_table import load_table
        table = load_table(['62'])
        headings = [str(n) for n in range(6201,6218)]
        leaves = [r.htsno for h in headings for r in table.children(h)]
        answers = {'scope':['in_scope','out_of_scope'], 'wearer':['men_or_boys','women_or_girls','babies'],
            'garment_heading':headings, 'fibre':['cotton','wool','man_made','silk','other_vegetable'],
            'subheading':sorted({normalize_hts(re.sub(r'\D','',c)[:6]) for c in leaves}), 'statistical_line':leaves}
        deps = {'scope':[], 'wearer':['scope'], 'garment_heading':['scope','wearer'], 'fibre':['scope'],
            'subheading':['garment_heading','fibre','wearer'], 'statistical_line':['subheading']}
        return [DecisionNodeSpec(node_id=n,question=n.replace('_',' ').capitalize()+'?',answers=a,
            method=Method.RULE,why_this_method='Verified chapter notes and official table branches are deterministic.',
            depends_on_facts=[f.name for f in self.fact_specs()],depends_on_nodes=deps[n],min_confidence=.8,
            legal_refs=[legal(table,'fibre' if n=='fibre' else 'wearer' if n=='wearer' else 'chapter')]) for n,a in answers.items()]

    def node_functions(self):
        return {'scope':scope,'wearer':wearer,'garment_heading':garment_heading,'fibre':fibre,
            'subheading':lambda f,p,t:walk(f,p,t,'subheading',True),
            'statistical_line':lambda f,p,t:walk(f,p,t,'statistical_line',False)}

    def final_code(self,facts,decisions,table):
        for spec in self.decision_map():
            decision = decisions.get(spec.node_id)
            if decision is None or decision.status != S.DECIDED or decision.answer not in spec.answers:
                return None, ['Unresolved decision: '+spec.node_id]
            if decision.confidence < .7 or any(r.excerpt.startswith('TODO') for r in decision.legal_refs):
                return None, ['Broker review or legal verification required: '+spec.node_id]
            if any(c.name in decision.facts_used for c in facts.conflicts):
                return None, ['Conflicting fact used by '+spec.node_id]
        if decisions['scope'].answer != 'in_scope':
            return None, ['Scope did not accept this product.']
        code = decisions['statistical_line'].answer
        row = table.get(code)
        if not row or len(re.sub(r'\D','',row.htsno)) != 10 or not code.startswith(decisions['subheading'].answer) or not code.startswith(decisions['garment_heading'].answer):
            return None, ['No matching official 10-digit statistical line.']
        return row.htsno, ['Verified official tariff statistical line; broker approval remains required.']


PACK = WovenPack()
