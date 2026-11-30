import socket
from scripts.submission_cases import run

def test_offline_pack(tmp_path,monkeypatch):
    def blocked(*args,**kwargs): raise AssertionError('Network forbidden')
    monkeypatch.setattr(socket,'create_connection',blocked)
    report=run(tmp_path, tmp_path/'no-live.json')
    assert report['total']==16 and report['failure_cases']==12
    assert report['ready_cases']==4
    ready=[r for r in report['rows'] if r['actual_gate']=='ready_for_approval']
    assert all(r['passed'] and len(r['actual_code'].replace('.', ''))==10 for r in ready)
    assert sum(r['passed'] for r in report['rows'])==13
    assert all(r['recording_note'] for r in report['rows'])
    for row in report['rows']:
        for name, value, quote in row['recorded_assertions']:
            assert quote in row['input_summary']
    assert report['simulated']==report['total'] and report['live']==0
    assert any(r.get('known_weakness') and not r['passed'] for r in report['rows'])
    assert not any('extraction' in reason.lower() for r in report['rows'] for reason in r['result']['gate_reasons'])
