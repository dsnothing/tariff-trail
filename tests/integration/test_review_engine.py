"""Actual API, extractor, provider adapter and PACKs; fake HTTP transport only."""
import io
import json
from unittest.mock import Mock

from fastapi.testclient import TestClient
import pytest

from api.main import create_app
from engine import llm


HEADERS = {'X-Actor':'review-test', 'X-Role':'analyst'}
TEXT = ("Men's short-sleeve crew-neck T-shirt, 100% cotton jersey knit, solid navy. "
        "Hemmed bottom with no bottom tightening. No lining. This is a non-thermal casual shirt.")
VALUES = [('garment_category','T-shirt','T-shirt'), ('intended_wearer','men',"Men's"),
    ('fabric_construction','knit','jersey knit'), ('fibre_composition',{'cotton':100},'100% cotton'),
    ('all_white',False,'solid navy'), ('bottom_tightening',False,'no bottom tightening'),
    ('thermal',False,'non-thermal casual shirt')]


@pytest.mark.parametrize('available', [True, False])
def test_real_api_engine_with_fake_provider_transport(tmp_path, monkeypatch, available):
    monkeypatch.setenv('TT_LLM_PROVIDER','anthropic')
    monkeypatch.setenv('TT_LLM_MODEL','test-only')
    monkeypatch.setenv('ANTHROPIC_API_KEY','fake-test-key')
    def transport(req, **kwargs):
        assert req.get_header('X-api-key') == 'fake-test-key'
        assert req.get_header('Authorization') is None
        if not available:
            raise TimeoutError('DO-NOT-LEAK')
        body = json.loads(req.data)
        document = json.loads(body['messages'][0]['content'])['documents'][0]
        facts = [dict(name=n, value=v, confidence=.99, sources=[dict(doc_id=document['doc_id'],
            start=TEXT.index(q), end=TEXT.index(q)+len(q), quote=q)]) for n,v,q in VALUES]
        return io.StringIO(json.dumps({'stop_reason':'end_turn', 'content':[
            {'type':'text','text':json.dumps({'facts':facts})}]}))
    wire = Mock(side_effect=transport)
    monkeypatch.setattr(llm.request,'urlopen',wire)
    with TestClient(create_app(db_path=tmp_path / 'engine-review.sqlite3')) as client:
        case_id = client.post('/cases',json={'text':TEXT},headers=HEADERS).json()['case_id']
        response = client.post(f'/cases/{case_id}/classify',headers=HEADERS)
        assert response.status_code == 200
        result = response.json()
        if available:
            assert result['gate'] == 'ready_for_approval', result
            assert result['hts_code'] == '6109.10.0012'
            facts = client.get(f'/cases/{case_id}',headers=HEADERS).json()['facts']
            assert facts['facts']['all_white']['sources'][0]['quote'] == 'solid navy'
        else:
            assert result['gate'] == 'needs_broker_review'
            assert result['hts_code'] is None
            assert 'Fact extraction provider unavailable; no facts inferred.' in result['gate_reasons']
            assert 'DO-NOT-LEAK' not in response.text
    wire.assert_called_once()
