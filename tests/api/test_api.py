from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from threading import Event

from fastapi.testclient import TestClient
import pytest

from api.main import create_app
from api.store import now
from contracts.models import (AuditEvent, ClassificationResult, Draft, Fact, FactConflict,
                              FactSet, Gate, Method, RegisterEntry, SourceSpan)


def headers(role='analyst'):
    return {'X-Actor': 'Test person', 'X-Role': role}


@pytest.fixture
def setup(tmp_path):
    app = create_app(tmp_path / 'api.sqlite3')
    def extract(docs, *, case_id):
        fact = Fact(name='fabric_construction', value='knit', confidence=1, method=Method.LLM,
                    sources=[SourceSpan(doc_id=docs[0].doc_id, start=0, end=4, quote=docs[0].text[:4])])
        return FactSet(case_id=case_id, facts={fact.name: fact}, missing=['intended_wearer'],
                       conflicts=[FactConflict(name=fact.name, values=[fact], explanation='Test conflict'),
                                  FactConflict(name='other', values=[], explanation='Unresolved')])
    def classify(docs, facts, *, case_id):
        return ClassificationResult(case_id=case_id, pack_id='test', hts_code='6109.10.0012',
                                    tariff_edition='Test edition', decisions=[], overall_confidence=1,
                                    gate=Gate.READY_FOR_APPROVAL, gate_reasons=[], created_at=now())
    app.state.extract_documents = extract
    app.state.classify_facts = classify
    app.state.official_code = lambda code, edition: code == '6109.10.0012' and edition == 'Test edition'
    app.state.eval_reports_dir = tmp_path / 'reports'
    client = TestClient(app)
    return app, client


def case(client):
    response = client.post('/cases', headers=headers(), json={'text': 'knit cotton shirt', 'sku': 'SKU'})
    assert response.status_code == 200, response.text
    return response.json()['case_id']


def ready(client):
    cid = case(client)
    response = client.post(f'/cases/{cid}/classify', headers=headers())
    assert response.status_code == 200, response.text
    return cid


def approval(client, cid):
    result = client.get(f'/cases/{cid}', headers=headers()).json()['result']
    return {'sku': 'SKU', 'expected_result_created_at': result['created_at'] if result else '2000-01-01T00:00:00Z'}


def test_workflow_persistence_drafts_and_provenance(setup):
    app, client = setup
    cid = ready(client)
    bundle = client.get(f'/cases/{cid}', headers=headers('admin')).json()
    doc = bundle['documents'][0]
    assert doc['sha256'] == hashlib.sha256(doc['text'].encode()).hexdigest()
    assert doc['trusted'] is False
    for kind, role in [('supplier-email', 'analyst'), ('ruling-request', 'broker')]:
        response = client.post(f'/cases/{cid}/drafts/{kind}', headers=headers(role))
        draft = Draft.model_validate(response.json())
        assert draft.sent is False and 'DRAFT' in draft.body
    other_client = TestClient(create_app(app.state.store.path))
    assert len(other_client.get(f'/cases/{cid}', headers=headers()).json()['drafts']) == 2
    events = client.get('/audit', headers=headers(), params={'case_id': cid}).json()
    assert len(events) == 4
    for event in events:
        AuditEvent.model_validate(event)
    assert client.get('/audit/verify', headers=headers()).json() == {'ok': True, 'first_bad_seq': None}


@pytest.mark.parametrize('role', ['admin', 'system', 'bogus', None])
@pytest.mark.parametrize('action', ['create', 'classify', 'correct', 'approve', 'supplier', 'ruling', 'revert'])
def test_write_denials_are_audited(setup, role, action):
    _, client = setup
    cid = case(client)
    routes = {'create': ('/cases', {'text': 'shirt'}), 'classify': (f'/cases/{cid}/classify', None),
              'correct': (f'/cases/{cid}/facts/fabric_construction', {'value': 'woven', 'note': 'verified'}),
              'approve': (f'/cases/{cid}/approve', {'sku': 'SKU'}),
              'supplier': (f'/cases/{cid}/drafts/supplier-email', None),
              'ruling': (f'/cases/{cid}/drafts/ruling-request', None),
              'revert': ('/register/SKU/revert', {'to_version': 1, 'note': 'fix'})}
    path, body = routes[action]
    response = client.post(path, headers=headers(role) if role else {}, json=body)
    assert response.status_code == 403
    assert client.get('/audit', headers=headers()).json()[-1]['event_type'] == ('action_denied' if role else 'case_created')
    assert client.get('/audit/verify', headers=headers()).json()['ok']


@pytest.mark.parametrize('path', ['/register', '/register/SKU/history', '/audit', '/audit/verify', '/eval/latest'])
def test_read_headers_required(setup, path):
    _, client = setup
    assert client.get(path).status_code == 403
    assert client.get(path, headers={'X-Actor': ' ', 'X-Role': 'broker'}).status_code == 403
    for role in ['analyst', 'broker', 'admin']:
        assert client.get(path, headers=headers(role)).status_code == 200


def test_broker_actions_and_versioned_revert(setup):
    _, client = setup
    cid = ready(client)
    for path, body in [(f'/cases/{cid}/approve', {'sku': 'SKU'}),
                       (f'/cases/{cid}/drafts/ruling-request', None),
                       ('/register/SKU/revert', {'to_version': 1, 'note': 'fix'})]:
        assert client.post(path, headers=headers(), json=body).status_code == 403
    for version in [1, 2]:
        response = client.post(f'/cases/{cid}/approve', headers=headers('broker'), json=approval(client, cid))
        assert RegisterEntry.model_validate(response.json()).version == version
    entry = client.post('/register/SKU/revert', headers=headers('broker'),
                        json={'to_version': 1, 'note': 'Return to checked version'}).json()
    assert entry['version'] == 3 and entry['supersedes_version'] == 2
    history = client.get('/register/SKU/history', headers=headers()).json()
    assert [e['status'] for e in history] == ['superseded', 'reverted', 'active']
    assert client.get('/register', headers=headers()).json() == [entry]
    assert client.post('/register/SKU/revert', headers=headers('broker'), json={'to_version': 9, 'note': 'x'}).status_code == 404


def test_corrections_survive_extraction_and_invalidate(setup):
    app, client = setup
    cid = ready(client)
    client.post(f'/cases/{cid}/drafts/supplier-email', headers=headers())
    response = client.post(f'/cases/{cid}/facts/fabric_construction', headers=headers(), json={'value': 'woven', 'note': 'Checked label'})
    facts = response.json()
    assert facts['facts']['fabric_construction']['method'] == 'human'
    assert facts['facts']['fabric_construction']['sources']
    assert [c['name'] for c in facts['conflicts']] == ['other']
    bundle = client.get(f'/cases/{cid}', headers=headers()).json()
    assert bundle['result'] is None and bundle['drafts'] == []
    assert client.post(f'/cases/{cid}/approve', headers=headers('broker'), json=approval(client, cid)).status_code == 409
    old = app.state.classify_facts
    def inspect(docs, facts, *, case_id):
        assert facts.facts['fabric_construction'].value == 'woven'
        assert [c.name for c in facts.conflicts] == ['other']
        return old(docs, facts, case_id=case_id)
    app.state.classify_facts = inspect
    assert client.post(f'/cases/{cid}/classify', headers=headers()).status_code == 200
    assert client.post(f'/cases/{cid}/approve', headers=headers('broker'), json=approval(client, cid)).status_code == 200


def test_slow_classification_cannot_overwrite_correction(setup):
    app, client = setup
    cid = ready(client)
    started, release = Event(), Event()
    extract = app.state.extract_documents
    def slow(docs, *, case_id):
        started.set()
        assert release.wait(10)
        return extract(docs, case_id=case_id)
    app.state.extract_documents = slow
    with ThreadPoolExecutor() as pool:
        future = pool.submit(client.post, f'/cases/{cid}/classify', headers=headers())
        assert started.wait(10)
        try:
            assert client.post(f'/cases/{cid}/facts/fabric_construction', headers=headers(), json={'value': 'woven', 'note': 'Changed'}).status_code == 200
        finally:
            release.set()
        assert future.result().status_code == 409
    bundle = client.get(f'/cases/{cid}', headers=headers()).json()
    assert bundle['result'] is None
    assert bundle['facts']['facts']['fabric_construction']['value'] == 'woven'


def test_concurrent_versions_and_audit(setup):
    _, client = setup
    cid = ready(client)
    with ThreadPoolExecutor(max_workers=6) as pool:
        responses = list(pool.map(lambda _: client.post(f'/cases/{cid}/approve', headers=headers('broker'), json=approval(client, cid)), range(12)))
    assert all(r.status_code == 200 for r in responses)
    assert sorted(r.json()['version'] for r in responses) == list(range(1, 13))
    assert len(client.get('/register', headers=headers()).json()) == 1
    assert client.get('/audit/verify', headers=headers()).json()['ok']


@pytest.mark.parametrize('tamper', ['edit', 'gap', 'tail'])
def test_audit_tampering(setup, tamper):
    app, client = setup
    ready(client)
    with app.state.store.transaction() as db:
        if tamper == 'edit':
            raw = json.loads(db.execute('SELECT body FROM audit WHERE seq=1').fetchone()['body'])
            raw['actor']['name'] = 'Tampered'
            db.execute('UPDATE audit SET body=? WHERE seq=1', (json.dumps(raw),))
        else:
            db.execute('DELETE FROM audit WHERE seq=?', (1 if tamper == 'gap' else 2,))
    assert client.get('/audit/verify', headers=headers()).json() == {'ok': False, 'first_bad_seq': 2 if tamper == 'tail' else 1}


def test_transaction_rolls_back_register_and_case_if_audit_fails(setup, monkeypatch):
    app, client = setup
    cid = ready(client)
    def fail(*args, **kwargs):
        raise RuntimeError('simulated audit failure')
    monkeypatch.setattr(app.state.store, 'audit', fail)
    with pytest.raises(RuntimeError):
        client.post(f'/cases/{cid}/approve', headers=headers('broker'), json=approval(client, cid))
    assert client.get('/register', headers=headers()).json() == []
    with pytest.raises(RuntimeError):
        client.post(f'/cases/{cid}/facts/fabric_construction', headers=headers(), json={'value': 'woven', 'note': 'x'})
    assert client.get(f'/cases/{cid}', headers=headers()).json()['result'] is not None


@pytest.mark.parametrize('gate,code', [(Gate.NEEDS_BROKER_REVIEW, '6109.10.0012'), (Gate.NEEDS_SUPPLIER_INFO, None),
                                     (Gate.READY_FOR_APPROVAL, '9999.99.9999')])
def test_nonready_and_unofficial_approval_refused(setup, gate, code):
    app, client = setup
    old = app.state.classify_facts
    def result(docs, facts, *, case_id):
        return old(docs, facts, case_id=case_id).model_copy(update={'gate': gate, 'hts_code': code})
    app.state.classify_facts = result
    cid = ready(client)
    assert client.post(f'/cases/{cid}/approve', headers=headers('broker'), json=approval(client, cid)).status_code == 409


def test_failures_are_honest_and_input_validated(setup):
    app, client = setup
    cid = case(client)
    def fail(*args, **kwargs):
        raise RuntimeError('secret should not be exposed')
    app.state.extract_documents = fail
    response = client.post(f'/cases/{cid}/classify', headers=headers())
    assert response.status_code == 503 and 'secret' not in response.text
    assert client.get(f'/cases/{cid}', headers=headers()).json()['result'] is None
    assert client.post(f'/cases/{cid}/facts/x', headers=headers(), json={'value': 'x', 'note': ' '}).status_code == 422
    assert client.post('/cases', headers=headers(), json={'text': ' '}).status_code == 422
    assert client.get('/cases/missing', headers=headers()).status_code == 404
    assert client.post(f'/cases/{cid}/approve', headers=headers('broker'), json={'sku': ' '}).status_code == 422


def test_null_correction_does_not_resolve_conflicts(setup):
    _, client = setup
    cid = ready(client)
    facts = client.post(f'/cases/{cid}/facts/fabric_construction', headers=headers(),
                        json={'value': None, 'note': 'Supplier withdrew claim'}).json()
    assert 'fabric_construction' in facts['missing']
    assert 'fabric_construction' in [c['name'] for c in facts['conflicts']]


def test_conflicting_classifications_publish_only_one_revision(setup):
    app, client = setup
    cid = case(client)
    started, release = Event(), Event()
    extract = app.state.extract_documents
    def slow(docs, *, case_id):
        started.set()
        assert release.wait(10)
        return extract(docs, case_id=case_id)
    app.state.extract_documents = slow
    with ThreadPoolExecutor() as pool:
        first = pool.submit(client.post, f'/cases/{cid}/classify', headers=headers())
        assert started.wait(10)
        app.state.extract_documents = extract
        try:
            assert client.post(f'/cases/{cid}/classify', headers=headers()).status_code == 200
        finally:
            release.set()
        assert first.result().status_code == 409
    events = client.get('/audit', headers=headers()).json()
    assert [e['event_type'] for e in events].count('classification_completed') == 1


def test_official_validator_checks_format_edition_and_existence():
    from api.main import official_code
    from data.hts_table import load_table
    table = load_table()
    assert official_code('6109.10.0012', table.edition)
    assert not official_code('6109.10.0012', 'unknown')
    assert not official_code('9999.99.9999', table.edition)
    assert not official_code('6109100012', table.edition)
    assert not official_code('6109.10.00', table.edition)


def test_raw_document_text_is_not_trimmed(setup):
    _, client = setup
    text = '  knit shirt\n'
    cid = client.post('/cases', headers=headers(), json={'text': text}).json()['case_id']
    doc = client.get(f'/cases/{cid}', headers=headers()).json()['documents'][0]
    assert doc['text'] == text and doc['sha256'] == hashlib.sha256(text.encode()).hexdigest()


@pytest.mark.parametrize('origin', ['http://localhost:5173', 'http://127.0.0.1:5173', 'http://localhost:4173', 'http://127.0.0.1:4173'])
def test_local_frontend_cors(setup, origin):
    _, client = setup
    preflight = {'Origin': origin, 'Access-Control-Request-Method': 'POST',
                 'Access-Control-Request-Headers': 'content-type,x-actor,x-role'}
    response = client.options('/cases', headers=preflight)
    assert response.status_code == 200
    assert response.headers['access-control-allow-origin'] == preflight['Origin']
    assert client.options('/cases', headers=dict(preflight, Origin='https://unrelated.example')).status_code == 400


def test_eval_reports_filtering(setup):
    app, client = setup
    root = app.state.eval_reports_dir
    common = dict(created_at=now().isoformat(), tariff_edition='HTSUS test edition', system='tariff_trail',
                  pack_id=None, n_cases=2, accuracy_4=.5, accuracy_6=.5, accuracy_10=.5,
                  abstain_rate=.5, accuracy_when_ready=1, notes=[])
    for name, changes, meta in [
        ('real', {}, {'dummy': False, 'requested_system': 'tariff_trail', 'selected_sources': {'cbp_ruling': 2}}),
        ('dummy', {}, {'dummy': True}), ('unknown', {'tariff_edition': 'unknown'}, {}),
        ('synthetic', {'notes': ['SYNTHETIC HARNESS']}, {})]:
        directory = root / name
        directory.mkdir(parents=True)
        (directory / 'report.json').write_text(json.dumps(dict(common, run_id=name, **changes)))
        (directory / 'metadata.json').write_text(json.dumps(meta))
    reports = client.get('/eval/latest', headers=headers()).json()
    assert [r['run_id'] for r in reports] == ['real']


@pytest.mark.parametrize('timestamp', [None, 0, '0', '2026-11-29T12:00:00', 'bad'])
def test_approval_requires_iso_timezone_identity(setup, timestamp):
    _, client = setup
    cid = ready(client)
    assert client.post(f'/cases/{cid}/approve', headers=headers('broker'),
        json={'sku': 'SKU', 'expected_result_created_at': timestamp}).status_code == 422
