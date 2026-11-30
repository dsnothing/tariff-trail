import io
import json
import socket
from urllib.error import HTTPError
import pytest
from engine.llm import ProviderClient, LLMError
from engine import llm

@pytest.mark.parametrize('status,enum', [(503,'UNAVAILABLE'),(400,'INVALID_ARGUMENT')])
def test_http(monkeypatch,status,enum):
    def fail(*a,**kw):
        raise HTTPError('secret-url',status,'secret-body',{},io.BytesIO(json.dumps({'error':{'status':enum,'message':'secret-key secret-body'}}).encode()))
    monkeypatch.setattr(llm.request,'urlopen',fail)
    with pytest.raises(LLMError) as caught:
        ProviderClient('google','model','secret-key').complete_json(system='',user='',json_schema={})
    e=caught.value
    assert (e.kind,e.http_status,e.provider_status)==('http',status,enum)
    assert 'secret' not in str(e)+repr(e.diagnostic())
    assert e.latency_s>=0

@pytest.mark.parametrize('mode,kind', [('timeout','timeout'),('MAX_TOKENS','incomplete'),('bad','invalid_json')])
def test_output(monkeypatch,mode,kind):
    def reply(*a,**kw):
        if mode=='timeout': raise socket.timeout('secret')
        return io.BytesIO(json.dumps({'candidates':[{'finishReason': 'MAX_TOKENS' if mode=='MAX_TOKENS' else 'STOP','content':{'parts':[{'text':'bad-secret-json'}]}}]}).encode())
    monkeypatch.setattr(llm.request,'urlopen',reply)
    with pytest.raises(LLMError) as caught:
        ProviderClient('google','m','key').complete_json(system='',user='',json_schema={})
    assert caught.value.kind==kind
    assert caught.value.finish_reason==('MAX_TOKENS' if mode=='MAX_TOKENS' else ('STOP' if mode=='bad' else None))
    assert 'secret' not in str(caught.value)

def test_thinking(monkeypatch):
    monkeypatch.setenv('TT_LLM_THINKING','low')
    def reply(req,**kw):
        assert json.loads(req.data)['generationConfig']['thinkingConfig']=={'thinkingLevel':'low'}
        return io.BytesIO(b'{"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":"{}"}]}}]}')
    monkeypatch.setattr(llm.request,'urlopen',reply)
    assert ProviderClient('google','m','key').complete_json(system='',user='',json_schema={})=={}
