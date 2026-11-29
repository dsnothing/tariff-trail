"""Demo-role HTTP API. No filing, sending, or payment integrations exist."""
import base64
import binascii
import hashlib
import json
import os
from pathlib import Path
import re
from typing import Annotated, Any
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.responses import Response, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator

from contracts.models import (Actor, ClassificationResult, DocKind, Draft, EvalReport,
                              Fact, FactConflict, FactSet, Gate, Method, RegisterEntry,
                              Role, SourceDocument)
from api.store import Store, encode, now

ROOT = Path(__file__).resolve().parents[1]


class Body(BaseModel):
    model_config = ConfigDict(extra='forbid')

    @field_validator('note', 'sku', 'text', check_fields=False)
    @classmethod
    def nonblank(cls, value):
        if value is not None and not value.strip():
            raise ValueError('Must not be blank')
        return value


class CreateCase(Body):
    text: str = Field(min_length=1)
    filename: str | None = None
    sku: str | None = None


class URLCase(Body):
    url: str
    sku: str | None = None

class FileCase(Body):
    filename: str
    content_base64: str
    sku: str | None = None

class Override(Body):
    # Keep raw JSON types until FactSpec validation; do not coerce strings/bools into composition numbers.
    value: Any
    note: str = Field(min_length=1)


class Approve(Body):
    expected_result_created_at: AwareDatetime
    sku: str = Field(min_length=1)
    note: str | None = None

    @field_validator('expected_result_created_at', mode='before')
    @classmethod
    def iso_identity(cls, value):
        if not isinstance(value, str) or 'T' not in value:
            raise ValueError('Expected an ISO result timestamp with timezone')
        return value


class Revert(Body):
    to_version: int = Field(ge=1)
    note: str = Field(min_length=1)


def extract_documents(docs, *, case_id):
    from engine.extractor import extract_documents as extract
    return extract(docs, case_id=case_id)


def classify_facts(docs, facts, *, case_id):
    from engine.pipeline import classify_facts as classify
    return classify(docs, facts, case_id=case_id)


def official_code(code, edition):
    from data.hts_table import load_table
    table = load_table()
    return bool(code and re.fullmatch(r'\d{4}\.\d{2}\.\d{4}', code)
                and table.get(code) and edition == table.edition)


def overlay(facts, overrides):
    from engine.extractor import fact_specs, valid_value
    specs = fact_specs()
    invalid = {name for name, raw in overrides.items()
               if name not in specs or (raw['value'] is not None and not valid_value(raw['value'], specs[name]))}
    for name in invalid:
        facts.facts.pop(name, None)
    if invalid:
        facts.conflicts.append(FactConflict(name='__overrides__', values=[],
            explanation='Invalid saved corrections require review; correct or clear: ' + ', '.join(sorted(invalid))))
    overrides = {name: raw for name, raw in overrides.items() if name not in invalid}
    for name, raw in overrides.items():
        if raw['value'] is None:
            facts.facts.pop(name, None)
        else:
            facts.facts[name] = Fact.model_validate(raw)
    resolved = {name for name, raw in overrides.items() if raw['value'] is not None}
    facts.conflicts = [c for c in facts.conflicts if c.name not in resolved]
    facts.missing = sorted((set(facts.missing) - resolved) | {name for name, raw in overrides.items() if raw['value'] is None})
    return facts


def load_case(db, case_id):
    row = db.execute('SELECT * FROM cases WHERE id=?', (case_id,)).fetchone()
    if row is None:
        raise HTTPException(404, 'Case not found')
    return row['revision'], json.loads(row['body'])


def save_case(db, case_id, revision, body):
    db.execute('UPDATE cases SET revision=?, body=? WHERE id=?', (revision, encode(body), case_id))


def register_history(db, sku):
    return [json.loads(r['body']) for r in db.execute('SELECT body FROM register WHERE sku=? ORDER BY version', (sku,))]


def append_register(db, sku, source, actor, note, reverting=False):
    history = register_history(db, sku)
    for entry in history:
        if entry['status'] == 'active':
            entry['status'] = 'reverted' if reverting else 'superseded'
            db.execute('UPDATE register SET body=? WHERE sku=? AND version=?', (encode(entry), sku, entry['version']))
    entry = RegisterEntry(sku=sku, version=history[-1]['version'] + 1 if history else 1,
                          hts_code=source['hts_code'], case_id=source['case_id'],
                          tariff_edition=source['tariff_edition'], approved_by=actor,
                          approved_at=now(), supersedes_version=history[-1]['version'] if history else None,
                          status='active', note=note).model_dump(mode='json')
    db.execute('INSERT INTO register VALUES (?, ?, ?)', (sku, entry['version'], encode(entry)))
    return entry


def latest_reports(directory):
    latest = {}
    for path in Path(directory).glob('*/report.json'):
        try:
            report = EvalReport.model_validate_json(path.read_text(encoding='utf-8'))
            meta = json.loads(path.with_name('metadata.json').read_text(encoding='utf-8'))
            label = (' '.join(report.notes) + ' ' + report.run_id + ' ' + report.tariff_edition).lower()
            if (meta.get('dummy') is not False or meta.get('requested_system') != report.system
                    or meta.get('selected_sources') != {'cbp_ruling': report.n_cases}
                    or report.n_cases <= 0 or not report.tariff_edition.strip()
                    or any(word in label for word in ('dummy', 'synthetic', 'harness', 'unknown', 'unverified'))):
                continue
        except (OSError, ValueError, TypeError):
            continue
        key = (report.system, report.pack_id)
        if key not in latest or latest[key].created_at < report.created_at:
            latest[key] = report
    return list(latest.values())


def create_app(db_path=None):
    app = FastAPI(title='Tariff Trail', description='Demo authentication; broker approval only.')
    app.add_middleware(CORSMiddleware,
                       allow_origins=[origin.strip() for origin in os.environ.get(
                           'TT_CORS_ORIGINS', 'http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173').split(',') if origin.strip()],
                       allow_methods=['GET', 'POST'], allow_headers=['Content-Type', 'X-Actor', 'X-Role'])
    store = Store(db_path or os.environ.get('TT_DB_PATH', str(ROOT / 'api' / 'tariff_trail.sqlite3')))
    app.state.store = store
    app.state.extract_documents = extract_documents
    app.state.classify_facts = classify_facts
    app.state.official_code = official_code
    app.state.eval_reports_dir = ROOT / 'eval' / 'reports'

    def permission(*roles):
        def check(request: Request):
            name = request.headers.get('X-Actor', '').strip()
            raw_role = request.headers.get('X-Role', '')
            valid = name and raw_role in ('analyst', 'broker', 'admin')
            actor = Actor(name=name or 'anonymous', role=raw_role if valid else Role.SYSTEM)
            if not valid or raw_role not in roles:
                if name or raw_role:
                    with store.transaction() as db:
                        store.audit(db, actor, 'action_denied', request.path_params.get('case_id'),
                                    path=request.url.path, method=request.method,
                                    reason='Missing/invalid demo headers or role not permitted')
                raise HTTPException(403, 'Required demo headers missing/invalid, or role not permitted')
            return actor
        return check

    Read = Annotated[Actor, Depends(permission('analyst', 'broker', 'admin'))]
    Write = Annotated[Actor, Depends(permission('analyst', 'broker'))]
    Broker = Annotated[Actor, Depends(permission('broker'))]

    @app.exception_handler(RequestValidationError)
    async def ingestion_validation(request, error):
        if request.url.path in ('/cases/file', '/cases/url'):
            if request.headers.get('X-Actor','').strip() and request.headers.get('X-Role') in ('analyst','broker'):
                with store.transaction() as db:
                    store.audit(db, Actor(name='request', role=Role.SYSTEM), 'ingestion_failed', category='invalid_request')
            return JSONResponse(status_code=422, content={'detail':'Invalid ingestion request.'})
        return await request_validation_exception_handler(request, error)

    @app.middleware('http')
    async def body_limit(request, call_next):
        if request.method == 'POST' and request.url.path in ('/cases/file','/cases/url'):
            size = 0
            chunks = []
            async for chunk in request.stream():
                size += len(chunk)
                if size > 12*1024*1024:
                    if request.headers.get('X-Actor','').strip() and request.headers.get('X-Role') in ('analyst','broker'):
                        with store.transaction() as db:
                            store.audit(db, Actor(name='request', role=Role.SYSTEM), 'ingestion_failed', category='body_limit')
                    return JSONResponse(status_code=413, content={'detail':'Request body exceeds 12 MB.'})
                chunks.append(chunk)
            request._body = b''.join(chunks)
        return await call_next(request)

    def persist_ingested(doc, raw, sku, actor):
        from urllib.parse import urlsplit
        case_id = uuid4().hex
        bundle = dict(documents=[doc.model_dump(mode='json')], facts=FactSet(case_id=case_id).model_dump(mode='json'), result=None, drafts=[], overrides={}, sku=sku)
        with store.transaction() as db:
            db.execute('INSERT OR IGNORE INTO blobs VALUES (?, ?)', (doc.sha256, raw))
            db.execute('INSERT INTO cases VALUES (?, 0, ?)', (case_id, encode(bundle)))
            store.audit(db, actor, 'case_created', case_id, origin=doc.origin, sha256=doc.sha256, source_url_host=urlsplit(doc.source_url).hostname if doc.source_url else None)
        return dict(case_id=case_id, origin=doc.origin, limitations=doc.limitations)

    def ingestion_failed(actor, error):
        with store.transaction() as db:
            store.audit(db, actor, 'ingestion_failed', category=str(error.status))
        raise HTTPException(error.status, error.message)

    @app.post('/cases/url')
    def create_url(body: URLCase, actor: Write):
        from engine.ingest import IngestError
        from engine.ingest.urlfetch import fetch
        from engine.ingest.document import ingest
        try:
            raw, media, final = fetch(body.url)
            doc = ingest(raw, media=media, requested_url=body.url, source_url=final)
        except IngestError as error: return ingestion_failed(actor, error)
        return persist_ingested(doc, raw, body.sku, actor)

    @app.post('/cases/file')
    def create_file(body: FileCase, actor: Write):
        from engine.ingest import IngestError
        from engine.ingest.document import ingest
        try:
            try: raw = base64.b64decode(body.content_base64, validate=True)
            except (ValueError, binascii.Error): raise IngestError(400, 'Invalid base64 source.') from None
            doc = ingest(raw, filename=body.filename)
        except IngestError as error: return ingestion_failed(actor, error)
        return persist_ingested(doc, raw, body.sku, actor)

    @app.get('/cases/{case_id}/documents/{doc_id}/original')
    def original(case_id: str, doc_id: str, actor: Read):
        with store.transaction() as db:
            _, body = load_case(db, case_id)
            doc = next((d for d in body['documents'] if d['doc_id']==doc_id and d.get('has_original')), None)
            row = db.execute('SELECT data FROM blobs WHERE sha256=?', (doc['sha256'],)).fetchone() if doc else None
        if row is None: raise HTTPException(404, 'Original source not found.')
        return Response(content=row['data'], media_type=doc['media_type'], headers={'X-Content-Type-Options':'nosniff','Content-Security-Policy':'sandbox','Content-Disposition':'attachment; filename="original"'})

    @app.post('/cases')
    def create(body: CreateCase, actor: Write):
        case_id = uuid4().hex
        doc = SourceDocument(doc_id=uuid4().hex, kind=DocKind.SUPPLIER_SPEC,
                             filename=body.filename, sha256=hashlib.sha256(body.text.encode()).hexdigest(),
                             received_at=now(), text=body.text, trusted=False, origin="uploaded_text" if body.filename else "pasted_text")
        bundle = dict(documents=[doc.model_dump(mode='json')], facts=FactSet(case_id=case_id).model_dump(mode='json'),
                      result=None, drafts=[], overrides={}, sku=body.sku)
        with store.transaction() as db:
            db.execute('INSERT INTO cases VALUES (?, 0, ?)', (case_id, encode(bundle)))
            store.audit(db, actor, 'case_created', case_id, doc_id=doc.doc_id, sha256=doc.sha256, origin=doc.origin)
        return {'case_id': case_id}

    @app.get('/cases/{case_id}')
    def get_case(case_id: str, actor: Read):
        with store.transaction() as db:
            _, body = load_case(db, case_id)
        return {key: body[key] for key in ('documents', 'facts', 'result', 'drafts', 'sku')}

    @app.post('/cases/{case_id}/classify')
    def classify(case_id: str, actor: Write):
        with store.transaction() as db:
            revision, body = load_case(db, case_id)
        docs = [SourceDocument.model_validate(d) for d in body['documents']]
        try:
            facts = FactSet.model_validate(app.state.extract_documents(docs, case_id=case_id))
            if facts.case_id != case_id:
                raise ValueError('Extractor case mismatch')
            facts = overlay(facts, body['overrides'])
            result = ClassificationResult.model_validate(app.state.classify_facts(docs, facts, case_id=case_id))
            if result.case_id != case_id:
                raise ValueError('Classifier case mismatch')
        except Exception:
            with store.transaction() as db:
                store.audit(db, actor, 'classification_failed', case_id, reason='Engine unavailable or invalid output')
            raise HTTPException(503, 'Classification unavailable; no new result was saved') from None
        with store.transaction() as db:
            current, body = load_case(db, case_id)
            if current != revision:
                stale = True
                store.audit(db, actor, 'classification_discarded', case_id, reason='Case changed while classifying')
            else:
                stale = False
                body.update(facts=facts.model_dump(mode='json'), result=result.model_dump(mode='json'), drafts=[])
                save_case(db, case_id, revision + 1, body)
                store.audit(db, actor, 'classification_completed', case_id, result=body['result'], facts=body['facts'])
        if stale:
            raise HTTPException(409, 'Case changed while classifying; classify again')
        return result

    @app.post('/cases/{case_id}/facts/{name}')
    def correct(case_id: str, name: str, body: Override, actor: Write):
        from engine.extractor import fact_specs, valid_value
        spec = fact_specs().get(name)
        if spec is not None and body.value is not None and not valid_value(body.value, spec):
            raise HTTPException(422, 'Unknown fact name or invalid value for the declared fact type')
        with store.transaction() as db:
            revision, case = load_case(db, case_id)
            if spec is None:
                if body.value is not None or name not in case['overrides']:
                    raise HTTPException(422, 'Unknown fact name')
                # Recovery for pre-validation states: only an existing legacy override may be cleared.
                del case['overrides'][name]
                case['facts']['facts'].pop(name, None)
                case['facts']['missing'] = [n for n in case['facts']['missing'] if n != name]
                case['facts']['conflicts'] = [c for c in case['facts']['conflicts'] if c['name'] != name]
                case.update(result=None, drafts=[])
                save_case(db, case_id, revision + 1, case)
                store.audit(db, actor, 'fact_override', case_id, name=name, cleared_legacy=True, note=body.note)
                return FactSet.model_validate(case['facts'])
            previous = case['facts']['facts'].get(name)
            fact = Fact(name=name, value=body.value, confidence=1, method=Method.HUMAN,
                        unit=spec.unit, sources=previous['sources'] if previous else [], note=body.note)
            case['overrides'][name] = fact.model_dump(mode='json')
            facts = overlay(FactSet.model_validate(case['facts']), case['overrides'])
            case.update(facts=facts.model_dump(mode='json'), result=None, drafts=[])
            save_case(db, case_id, revision + 1, case)
            store.audit(db, actor, 'fact_override', case_id, name=name, previous=previous,
                        fact=fact.model_dump(mode='json'))
        return facts

    @app.post('/cases/{case_id}/approve')
    def approve(case_id: str, body: Approve, actor: Broker):
        with store.transaction() as db:
            revision, case = load_case(db, case_id)
            result = case['result']
            if not result or result['gate'] != Gate.READY_FOR_APPROVAL:
                raise HTTPException(409, 'A current ready classification is required. Refresh the case and classify again.')
            if ClassificationResult.model_validate(result).created_at != body.expected_result_created_at:
                raise HTTPException(409, 'Classification changed. Refresh the case and review the new result before approving.')
            if case.get('sku') is not None and case['sku'] != body.sku:
                raise HTTPException(409, 'SKU does not match this case. Refresh the case and use its assigned SKU.')
            if not app.state.official_code(result['hts_code'], result['tariff_edition']):
                raise HTTPException(409, 'Code or tariff edition is not in the official table')
            entry = append_register(db, body.sku, result, actor, body.note)
            case['sku'] = body.sku
            save_case(db, case_id, revision, case)
            store.audit(db, actor, 'register_approve', case_id, entry=entry)
        return entry

    def draft(case_id, actor, kind):
        with store.transaction() as db:
            revision, case = load_case(db, case_id)
            if kind == 'supplier_email':
                facts = FactSet.model_validate(case['facts'])
                branch_missing = case['result']['missing_facts'] if case['result'] else []
                missing = sorted(n for n in set(facts.missing + branch_missing + [c.name for c in facts.conflicts]) if not n.startswith('__'))
                message = 'Please confirm these product facts: ' + (', '.join(missing) or 'construction, fibre composition, intended wearer and product features') + '.'
            else:
                message = 'Broker review required before submitting any ruling request.\nProduct documents:\n' + '\n'.join(d['text'] for d in case['documents'])
                if case['result']:
                    message += '\nProposed classification for review: ' + (case['result']['hts_code'] or 'unresolved')
            item = Draft(draft_id=uuid4().hex, kind=kind, case_id=case_id,
                         subject='Product information request' if kind == 'supplier_email' else 'Ruling request for broker review',
                         body='DRAFT — review and send manually.\n' + message, created_by=actor, created_at=now())
            case['drafts'].append(item.model_dump(mode='json'))
            save_case(db, case_id, revision, case)
            store.audit(db, actor, 'draft_' + kind, case_id, draft_id=item.draft_id, sent=False)
        return item

    @app.post('/cases/{case_id}/drafts/supplier-email')
    def supplier_draft(case_id: str, actor: Write):
        return draft(case_id, actor, 'supplier_email')

    @app.post('/cases/{case_id}/drafts/ruling-request')
    def ruling_draft(case_id: str, actor: Broker):
        return draft(case_id, actor, 'ruling_request')

    @app.get('/register')
    def register(actor: Read):
        with store.transaction() as db:
            entries = [json.loads(r['body']) for r in db.execute('SELECT body FROM register ORDER BY sku, version')]
        return [e for e in entries if e['status'] == 'active']

    @app.get('/register/{sku}/history')
    def history(sku: str, actor: Read):
        with store.transaction() as db:
            return register_history(db, sku)

    @app.post('/register/{sku}/revert')
    def revert(sku: str, body: Revert, actor: Broker):
        with store.transaction() as db:
            target = next((e for e in register_history(db, sku) if e['version'] == body.to_version), None)
            if target is None:
                raise HTTPException(404, 'Register version not found')
            if not app.state.official_code(target['hts_code'], target['tariff_edition']):
                raise HTTPException(409, 'Historical code/edition requires fresh classification')
            entry = append_register(db, sku, target, actor, body.note, reverting=True)
            store.audit(db, actor, 'register_revert', entry['case_id'], to_version=body.to_version, entry=entry)
        return entry

    @app.get('/audit')
    def audit(actor: Read, case_id: str | None = None):
        with store.transaction() as db:
            events = [json.loads(r['body']) for r in db.execute('SELECT body FROM audit ORDER BY seq')]
        return [e for e in events if case_id is None or e['case_id'] == case_id]

    @app.get('/audit/verify')
    def verify(actor: Read):
        with store.transaction() as db:
            return store.verify(db)

    @app.get('/eval/latest')
    def evaluation(actor: Read):
        return latest_reports(app.state.eval_reports_dir)

    return app


app = create_app()
