"""Offline safety/diagnostic checks; these do not constitute live evidence."""
import argparse
import io
import json
import subprocess
import socket
from urllib.error import HTTPError

import pytest
from scripts import live_final


def setup_report(tmp_path, monkeypatch, calls=None):
    monkeypatch.setattr(live_final, 'TARGET', tmp_path)
    monkeypatch.setattr(live_final, 'REPORT', tmp_path / 'report.json')
    monkeypatch.setenv('GEMINI_API_KEY', 'test-private-key')
    live_final.REPORT.write_text(json.dumps({'calls': calls or [{'status': 'started'}]}))


def test_http_error_records_status_and_redacts_key(tmp_path, monkeypatch):
    setup_report(tmp_path, monkeypatch)
    def fail(*args, **kwargs):
        raise HTTPError('https://example.invalid', 400, 'bad', {}, io.BytesIO(json.dumps({
            'error': {'status': 'INVALID_ARGUMENT', 'message': 'schema invalid test-private-key https://private.invalid/key'}
        }).encode()))
    monkeypatch.setattr(live_final.request, 'urlopen', fail)
    live_final.worker(argparse.Namespace(phase='tiny', model='gemini-3.8-flash'))
    saved = live_final.REPORT.read_text()
    row = json.loads(saved)['calls'][0]
    assert row['status'] == 'provider_failed'
    assert row['provider_error']['status'] == 'INVALID_ARGUMENT'
    assert row['diagnostic']['http_status'] == 400
    assert 'test-private-key' not in saved
    assert 'private.invalid' not in saved
    assert 'schema invalid' in row['provider_error']['message']


def test_six_call_cap_prevents_subprocess(tmp_path, monkeypatch):
    setup_report(tmp_path, monkeypatch, [{} for _ in range(6)])
    monkeypatch.setattr(live_final.sys, 'argv', ['live_final.py', '--phase', 'plain'])
    def forbidden(*args, **kwargs):
        pytest.fail('Budget guard must prevent launching a worker.')
    monkeypatch.setattr(live_final.subprocess, 'run', forbidden)
    with pytest.raises(SystemExit, match='budget exhausted'):
        live_final.main()


def test_extractor_swallowed_timeout_is_still_provider_failure(tmp_path, monkeypatch):
    setup_report(tmp_path, monkeypatch)
    (tmp_path / 'supplier-input.txt').write_text('Knit T-shirt. 100% cotton.')
    def fail(*args, **kwargs):
        raise socket.timeout('test-private-key')
    monkeypatch.setattr(live_final.request, 'urlopen', fail)
    live_final.worker(argparse.Namespace(phase='extract', model='gemini-3.8-flash'))
    row = json.loads(live_final.REPORT.read_text())['calls'][0]
    assert row['status'] == 'provider_failed'
    assert row['diagnostic']['kind'] == 'timeout'
    assert row['pipeline_result']['gate'] == 'needs_broker_review'
    assert row['pipeline_result']['hts_code'] is None
    assert row['extracted_facts']['facts'] == {}
    assert row['all_accepted_quotes_exact'] is None


def test_worker_deadline_is_saved_without_stdout_secrets(tmp_path, monkeypatch, capsys):
    setup_report(tmp_path, monkeypatch)
    live_final.REPORT.write_text('{"calls": []}')
    monkeypatch.setattr(live_final.sys, 'argv', ['live_final.py', '--phase', 'plain'])
    def timeout(*args, **kwargs):
        assert kwargs['timeout'] == 58
        raise subprocess.TimeoutExpired('worker', 58, output=b'test-private-key')
    monkeypatch.setattr(live_final.subprocess, 'run', timeout)
    live_final.main()
    assert json.loads(live_final.REPORT.read_text())['calls'][0]['status'] == 'deadline'
    assert 'test-private-key' not in capsys.readouterr().out
