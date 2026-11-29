"""Real HTTP/store/extractor/pack integration; only provider transport is fake."""
import json
from unittest.mock import Mock

from fastapi.testclient import TestClient
import pytest

from api.main import create_app
from engine import extractor, llm

TEXT = "Men's T-shirt; knit; 100% cotton.\nbottom tightening: false\nthermal: false\nall white: false\nUSD 100"
ANALYST = {'X-Actor': 'test-analyst', 'X-Role': 'analyst'}
BROKER = {'X-Actor': 'test-broker', 'X-Role': 'broker'}
VALUES = [
    ('garment_category', 'T-shirt', 'T-shirt'),
    ('intended_wearer', 'men', "Men's"),
    ('fabric_construction', 'knit', 'knit'),
    ('fibre_composition', {'cotton': 100}, '100% cotton'),
    ('bottom_tightening', False, 'bottom tightening: false'),
    ('thermal', False, 'thermal: false'),
    ('all_white', False, 'all white: false'),
    ('declared_value_usd', 100, 'USD 100'),
]


class FakeProvider:
    def complete_json(self, *, user, **kwargs):
        doc = json.loads(user)['documents'][0]
        items = []
        for name, value, quote in VALUES:
            start = doc['text'].index(quote)
            items.append(dict(name=name, value=value, confidence=.99, sources=[dict(
                doc_id=doc['doc_id'], start=start, end=start + len(quote), quote=quote)]))
        return {'facts': items}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(llm.request, 'urlopen', Mock(side_effect=AssertionError('No network')))
    monkeypatch.setattr(extractor, 'get_llm', lambda: FakeProvider())
    with TestClient(create_app(db_path=tmp_path / 'workflow.sqlite3')) as client:
        yield client


def test_actual_engine_approval_correction_reclassification_revert(client):
    created = client.post('/cases', json={'text': TEXT, 'sku': 'TEE-1'}, headers=ANALYST)
    assert created.status_code == 200
    case = '/cases/' + created.json()['case_id']
    classified = client.post(case + '/classify', headers=ANALYST)
    assert classified.status_code == 200
    assert classified.json()['gate'] == 'ready_for_approval'
    assert classified.json()['hts_code'] == '6109.10.0012'
    assert classified.json()['duty']['estimated_amount'] == 16.5
    approval = {'sku': 'TEE-1', 'expected_result_created_at': classified.json()['created_at']}
    assert client.post(case + '/approve', json=approval, headers=ANALYST).status_code == 403
    assert client.post(case + '/approve', json=approval, headers=BROKER).json()['version'] == 1
    changed = client.post(case + '/facts/fibre_composition', headers=ANALYST,
        json={'value': {'cotton': 80, 'polyester': 20}, 'note': 'Care label checked'})
    assert changed.status_code == 200
    assert changed.json()['facts']['fibre_composition']['value'] == {'cotton': 80, 'polyester': 20}
    assert client.get(case, headers=ANALYST).json()['result'] is None
    assert client.post(case + '/approve', json=approval, headers=BROKER).status_code == 409
    updated = client.post(case + '/classify', headers=ANALYST).json()
    assert updated['gate'] == 'ready_for_approval'
    assert client.post(case + '/approve', json=approval, headers=BROKER).status_code == 409
    approval['expected_result_created_at'] = updated['created_at']
    assert client.post(case + '/approve', json=approval, headers=BROKER).json()['version'] == 2
    restored = client.post('/register/TEE-1/revert', headers=BROKER,
        json={'to_version': 1, 'note': 'Restore reviewed version'})
    assert restored.status_code == 200 and restored.json()['version'] == 3
    assert len(client.get('/register/TEE-1/history', headers=ANALYST).json()) == 3
    assert client.get('/audit/verify', headers=ANALYST).json()['ok'] is True


def test_provider_failure_cannot_be_approved(client, monkeypatch):
    monkeypatch.setattr(extractor, 'get_llm', Mock(side_effect=llm.LLMError('Unavailable')))
    case_id = client.post('/cases', json={'text': TEXT}, headers=ANALYST).json()['case_id']
    result = client.post(f'/cases/{case_id}/classify', headers=ANALYST)
    assert result.status_code == 200
    assert result.json()['gate'] == 'needs_broker_review'
    assert result.json()['hts_code'] is None
    assert client.post(f'/cases/{case_id}/approve', json={
        'sku': 'BAD', 'expected_result_created_at': result.json()['created_at']}, headers=BROKER).status_code == 409
