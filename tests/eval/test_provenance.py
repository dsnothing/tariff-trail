"""Synthetic fixtures and fake providers only; these are not benchmark runs."""
import json

import pytest

from contracts.models import EvalCase, EvalPrediction, EvalReport, Gate
from data.hts_table import load_table
from eval import run_eval


def case():
    return EvalCase(case_id='fake-case', source='synthetic', split='dev',
                    pack_id='apparel_knit_61', input_text='A supplier describes a garment.', expected_hts=None)


@pytest.mark.parametrize('dependency', ['engine/pipeline.py', 'engine/extractor.py',
    'packs/apparel_knit_61/__init__.py', 'data/raw/notes/ch61.txt',
    'contracts/models.py', 'data/hts_table.py', 'eval/run_eval.py', 'eval/metrics.py'])
def test_source_change_invalidates_cache(monkeypatch, tmp_path, dependency):
    root = tmp_path / 'source'
    for name in ['data/hts_table.py', 'eval/run_eval.py', 'eval/metrics.py', dependency]:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('# original', encoding='utf-8')
    monkeypatch.setattr(run_eval, 'ROOT', root)
    calls = []
    def predict(text, *, case_id, system):
        calls.append(text)
        return EvalPrediction(case_id=case_id, system=system, predicted_hts=None,
                              confidence=0, gate=Gate.NEEDS_SUPPLIER_INFO, latency_s=0)
    monkeypatch.setattr(run_eval, 'predict', predict)
    cache = tmp_path / 'cache'
    run_eval.cached_prediction(case(), 'tariff_trail', cache)
    run_eval.cached_prediction(case(), 'tariff_trail', cache)
    assert len(calls) == 1
    (root / dependency).write_text('# changed', encoding='utf-8')
    run_eval.cached_prediction(case(), 'tariff_trail', cache)
    assert len(calls) == 2


@pytest.mark.parametrize('change', ['tariff', 'prompt', 'schema', 'provider', 'model'])
def test_other_provenance_changes_invalidate_cache(monkeypatch, tmp_path, change):
    calls = []
    def predict(text, *, case_id, system):
        calls.append(text)
        return EvalPrediction(case_id=case_id, system=system, predicted_hts=None,
                              confidence=0, gate=Gate.NEEDS_SUPPLIER_INFO, latency_s=0)
    monkeypatch.setattr(run_eval, 'predict', predict)
    run_eval.cached_prediction(case(), 'tariff_trail', tmp_path)
    if change == 'tariff':
        from types import SimpleNamespace
        monkeypatch.setattr(run_eval, 'load_table', lambda: SimpleNamespace(edition='different-content-snapshot'))
    elif change == 'prompt':
        monkeypatch.setattr(run_eval, 'BASELINE_PROMPT', 'changed')
    elif change == 'schema':
        monkeypatch.setattr(run_eval, 'BASELINE_SCHEMA', {'type': 'object'})
    else:
        monkeypatch.setenv('TT_LLM_' + change.upper(), 'changed')
    run_eval.cached_prediction(case(), 'tariff_trail', tmp_path)
    assert len(calls) == 2


@pytest.mark.parametrize('failure', ['configuration', 'timeout', 'schema'])
def test_strict_failure_not_cached_and_retry_succeeds(monkeypatch, tmp_path, failure):
    from engine import extractor
    from engine.extractor import ExtractionUnavailable
    from engine.llm import LLMError

    class Client:
        def complete_json(self, **kwargs):
            if failure == 'timeout':
                raise TimeoutError('fake transport timeout')
            return {'not_facts': []}

    def bad_client():
        if failure == 'configuration':
            raise LLMError('fake missing configuration')
        return Client()
    monkeypatch.setattr(extractor, 'get_llm', bad_client)
    with pytest.raises(ExtractionUnavailable):
        run_eval.cached_prediction(case(), 'tariff_trail', tmp_path)
    assert not list(tmp_path.rglob('*.json'))

    calls = []
    class RecoveredClient:
        def complete_json(self, **kwargs):
            calls.append(kwargs)
            return {'facts': []}  # Successful extraction with inadequate product facts.
    monkeypatch.setattr(extractor, 'get_llm', lambda: RecoveredClient())
    first = run_eval.cached_prediction(case(), 'tariff_trail', tmp_path)
    assert first.predicted_hts is None
    assert len(list(tmp_path.rglob('*.json'))) == 1
    assert run_eval.cached_prediction(case(), 'tariff_trail', tmp_path) == first
    assert len(calls) == 1


def test_runner_report_metadata_can_pass_latest_filter(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from api.main import create_app

    # A fake CBP-shaped record tests the API metadata filter, not real accuracy.
    fixture = case().model_copy(update={'source': 'cbp_ruling'})
    path = tmp_path / 'fixture.jsonl'
    path.write_text(fixture.model_dump_json() + '\n', encoding='utf-8')
    def predict(text, *, case_id, system):
        return EvalPrediction(case_id=case_id, system=system, predicted_hts=None,
                              confidence=0, gate=Gate.NEEDS_SUPPLIER_INFO, latency_s=0)
    monkeypatch.setattr(run_eval, 'predict', predict)
    destination = run_eval.main(['--split', 'dev', '--system', 'tariff_trail',
        '--cases-file', str(path), '--cache-dir', str(tmp_path/'cache'),
        '--output-dir', str(tmp_path/'reports')])
    report = EvalReport.model_validate_json((destination/'report.json').read_text())
    metadata = json.loads((destination/'metadata.json').read_text())
    assert report.tariff_edition == load_table().edition
    assert metadata['cache_provenance']['tariff_edition'] == report.tariff_edition
    assert metadata['dummy'] is False
    app = create_app(tmp_path/'api.sqlite3')
    app.state.eval_reports_dir = tmp_path/'reports'
    with TestClient(app) as client:
        response = client.get('/eval/latest', headers={'X-Actor': 'test', 'X-Role': 'analyst'})
    assert response.status_code == 200
    assert [item['run_id'] for item in response.json()] == [report.run_id]


def test_failed_extraction_writes_no_report(monkeypatch, tmp_path):
    from engine import extractor
    from engine.extractor import ExtractionUnavailable
    from engine.llm import LLMError

    def unavailable():
        raise LLMError('fake missing configuration')
    monkeypatch.setattr(extractor, 'get_llm', unavailable)
    path = tmp_path/'fixture.jsonl'
    path.write_text(case().model_dump_json(), encoding='utf-8')
    with pytest.raises(ExtractionUnavailable):
        run_eval.main(['--split', 'dev', '--system', 'tariff_trail',
            '--cases-file', str(path), '--cache-dir', str(tmp_path/'cache'),
            '--output-dir', str(tmp_path/'reports')])
    assert not (tmp_path/'reports').exists()
    assert not (tmp_path/'cache').exists()
