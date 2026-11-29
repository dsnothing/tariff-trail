"""Real API regressions and browser fixture. Only LLM HTTP transport is fake."""
import io
import json
import os
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import pytest
from fastapi.testclient import TestClient
from api.main import create_app
from api.store import encode
from engine import llm

TEXT = "Men's T-shirt; knit; 100% cotton.\nbottom tightening: false\nthermal: false\nall white: false\nUSD 100"
ANALYST = {'X-Actor': 'review analyst', 'X-Role': 'analyst'}
BROKER = {'X-Actor': 'review broker', 'X-Role': 'broker'}
VALUES = [('garment_category', 'T-shirt', 'T-shirt'), ('intended_wearer', 'men', "Men's"),
          ('fabric_construction', 'knit', 'knit'), ('fibre_composition', {'cotton': 100}, '100% cotton'),
          ('bottom_tightening', False, 'bottom tightening: false'), ('thermal', False, 'thermal: false'),
          ('all_white', False, 'all white: false'), ('declared_value_usd', 100, 'USD 100')]


def fake_transport(req, **kwargs):
    """Exercise real Anthropic adapter serialization, without opening any network socket."""
    assert req.full_url == 'https://api.anthropic.com/v1/messages'
    assert req.get_header('X-api-key') == 'fake-test-key'
    assert req.get_header('Authorization') is None
    doc = json.loads(json.loads(req.data)['messages'][0]['content'])['documents'][0]
    facts = []
    for name, value, quote in VALUES:
        start = doc['text'].index(quote)
        facts.append(dict(name=name, value=value, confidence=.99, sources=[dict(
            doc_id=doc['doc_id'], start=start, end=start + len(quote), quote=quote)]))
    return io.BytesIO(json.dumps({'stop_reason': 'end_turn', 'content': [
        {'type': 'text', 'text': json.dumps({'facts': facts})}]}).encode())


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv('TT_LLM_PROVIDER', 'anthropic')
    monkeypatch.setenv('TT_LLM_MODEL', 'fake-test-model')
    monkeypatch.setenv('ANTHROPIC_API_KEY', 'fake-test-key')
    monkeypatch.setattr(llm.request, 'urlopen', fake_transport)
    with TestClient(create_app(tmp_path / 'review.sqlite3')) as client:
        yield client


def ready(client, sku='TEE-REVIEW'):
    cid = client.post('/cases', headers=ANALYST, json={'text': TEXT, 'sku': sku}).json()['case_id']
    path = '/cases/' + cid
    response = client.post(path + '/classify', headers=ANALYST)
    assert response.status_code == 200, response.text
    assert response.json()['gate'] == 'ready_for_approval', response.text
    return path, response.json()


def identity(result, sku='TEE-REVIEW'):
    return dict(sku=sku, expected_result_created_at=result['created_at'])


def test_visible_identity_sku_and_revert(client):
    path, result = ready(client)
    assert client.get(path, headers=ANALYST).json()['sku'] == 'TEE-REVIEW'
    payload = identity(result)
    assert client.post(path + '/approve', headers=BROKER, json={'sku': 'TEE-REVIEW'}).status_code == 422
    assert client.post(path + '/approve', headers=ANALYST, json=payload).status_code == 403
    assert client.post(path + '/approve', headers=BROKER, json=identity(result, 'UNRELATED')).status_code == 409
    assert client.post(path + '/approve', headers=BROKER, json=payload).json()['version'] == 1
    assert client.post(path + '/facts/declared_value_usd', headers=ANALYST,
        json={'value': 200, 'note': 'Checked invoice'}).json()['facts']['declared_value_usd']['unit'] == 'USD'
    assert client.get(path, headers=ANALYST).json()['result'] is None
    assert client.post(path + '/approve', headers=BROKER, json=payload).status_code == 409
    updated = client.post(path + '/classify', headers=ANALYST).json()
    assert updated['duty']['estimated_amount'] == 33
    stale = client.post(path + '/approve', headers=BROKER, json=payload)
    assert stale.status_code == 409 and 'Refresh' in stale.json()['detail']
    assert client.post(path + '/approve', headers=BROKER, json=identity(updated)).json()['version'] == 2
    assert client.post('/register/TEE-REVIEW/revert', headers=BROKER,
        json={'to_version': 1, 'note': 'Restore reviewed version'}).json()['version'] == 3
    assert client.get('/audit/verify', headers=BROKER).json()['ok']
    events = client.get('/audit', headers=BROKER).json()
    assert {'action_denied', 'register_approve', 'register_revert', 'fact_override'} <= {e['event_type'] for e in events}


def test_initial_approval_binds_unbound_case(client):
    path, result = ready(client, None)
    assert client.get(path, headers=ANALYST).json()['sku'] is None
    assert client.post(path + '/approve', headers=BROKER, json=identity(result)).status_code == 200
    assert client.get(path, headers=ANALYST).json()['sku'] == 'TEE-REVIEW'
    assert client.post(path + '/approve', headers=BROKER, json=identity(result, 'REDIRECT')).status_code == 409


@pytest.mark.parametrize('name,value', [('fibre_compositon', {'cotton': 100}), ('thermal', 'false'),
    ('fibre_composition', {'cotton': '100'}), ('fibre_composition', {'cotton': True, 'polyester': 99}),
    ('intended_wearer', 'invalid'), ('declared_value_usd', -1), ('fibre_composition', {'cotton': 50})])
def test_invalid_corrections_do_not_persist(client, name, value):
    path, _ = ready(client)
    before = client.get(path, headers=ANALYST).json()
    assert client.post(path + '/facts/' + name, headers=ANALYST, json={'value': value, 'note': 'Bad'}).status_code == 422
    assert client.get(path, headers=ANALYST).json() == before


def test_unknown_null_and_legacy_recovery(client):
    path, _ = ready(client)
    assert client.post(path + '/facts/unknown', headers=ANALYST, json={'value': None, 'note': 'clear'}).status_code == 422
    cleared = client.post(path + '/facts/thermal', headers=ANALYST, json={'value': None, 'note': 'Unknown'}).json()
    assert 'thermal' not in cleared['facts']
    assert client.post(path + '/classify', headers=ANALYST).json()['hts_code'] is None
    # Simulate a state saved by the old API and recover it without editing SQLite manually in production.
    store = client.app.state.store
    with store.transaction() as db:
        row = db.execute('SELECT body FROM cases WHERE id=?', (path.split('/')[-1],)).fetchone()
        body = json.loads(row['body'])
        body['overrides']['fibre_compositon'] = dict(body['overrides']['thermal'], name='fibre_compositon', value='bad')
        db.execute('UPDATE cases SET body=? WHERE id=?', (encode(body), path.split('/')[-1]))
    assert client.post(path + '/classify', headers=ANALYST).status_code == 200
    assert client.post(path + '/facts/fibre_compositon', headers=ANALYST, json={'value': None, 'note': 'Remove old typo'}).status_code == 200
    assert client.post(path + '/facts/thermal', headers=ANALYST, json={'value': False, 'note': 'Confirmed'}).status_code == 200
    assert client.post(path + '/classify', headers=ANALYST).json()['gate'] == 'ready_for_approval'


def test_anonymous_flood_and_internal_markers(client):
    before = client.get('/audit', headers=ANALYST).json()
    for _ in range(10):
        assert client.get('/register').status_code == 403
    assert client.get('/audit', headers=ANALYST).json() == before
    assert client.post('/cases', headers={'X-Actor': 'admin', 'X-Role': 'admin'}, json={'text': TEXT}).status_code == 403
    assert client.get('/audit', headers=ANALYST).json()[-1]['event_type'] == 'action_denied'
    with patch.object(llm.request, 'urlopen', side_effect=RuntimeError('offline')):
        path, result = None, None
        cid = client.post('/cases', headers=ANALYST, json={'text': TEXT}).json()['case_id']
        path = '/cases/' + cid
        client.post(path + '/classify', headers=ANALYST)
    draft = client.post(path + '/drafts/supplier-email', headers=ANALYST).json()
    assert '__extraction__' not in draft['body']


def test_supplier_draft_includes_branch_required_fact(client):
    path, _ = ready(client)
    # Withdraw a branch-only fact, which is not a universally required extraction fact.
    client.post(path + '/facts/bottom_tightening', headers=ANALYST,
                json={'value': None, 'note': 'Supplier must confirm'})
    result = client.post(path + '/classify', headers=ANALYST).json()
    assert result['gate'] == 'needs_supplier_info'
    assert 'bottom_tightening' in result['missing_facts']
    draft = client.post(path + '/drafts/supplier-email', headers=ANALYST).json()
    assert 'bottom_tightening' in draft['body']


if __name__ == '__main__':
    import tempfile
    import uvicorn
    # Fake transport exists only in this test fixture process; production has no bypass.
    with tempfile.TemporaryDirectory(prefix='tt-real-browser-') as directory, patch.dict(os.environ, {
        'TT_LLM_PROVIDER': 'anthropic', 'TT_LLM_MODEL': 'fake-test-model', 'ANTHROPIC_API_KEY': 'fake-test-key'
    }), patch.object(llm.request, 'urlopen', fake_transport):
        uvicorn.run(create_app(Path(directory) / 'browser.sqlite3'), host='127.0.0.1', port=8769)
