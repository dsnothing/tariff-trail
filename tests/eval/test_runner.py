import json
from pathlib import Path
import subprocess
import sys
from types import ModuleType

import pytest

from contracts.models import ClassificationResult, EvalCase, EvalPrediction, EvalReport, Gate
from eval import run_eval


def fixture_case():
    return EvalCase(case_id="opaque-id", source="synthetic", split="dev", pack_id="apparel_knit_61",
                    input_text="Supplier shirt text only", expected_hts="6109.10.0012")


def test_dummy_cli_offline(tmp_path):
    result = subprocess.run([sys.executable, "-m", "eval.run_eval", "--split", "dev", "--system", "dummy",
                             "--cases-file", str(run_eval.ROOT/'eval/cases/synthetic_dev.jsonl'),
                             "--max-cases", "20", "--cache-dir", str(tmp_path/'cache'),
                             "--output-dir", str(tmp_path/'reports')], cwd=run_eval.ROOT, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert "DUMMY HARNESS ONLY" in result.stdout
    report_dir = next((tmp_path/'reports').iterdir())
    report = EvalReport.model_validate_json((report_dir/'report.json').read_text(encoding='utf-8'))
    assert report.n_cases == 20 and report.abstain_rate == 1
    assert report.accuracy_when_ready is None
    assert "DUMMY HARNESS ONLY" in (report_dir/'summary.md').read_text(encoding='utf-8')
    assert any('DUMMY' in note for note in report.notes)
    predictions = [EvalPrediction.model_validate_json(line) for line in (report_dir/'predictions.jsonl').read_text().splitlines()]
    assert len(predictions) == 20
    assert json.loads((report_dir/'metadata.json').read_text())['dummy'] is True


def test_no_engine_import_in_dummy(monkeypatch):
    monkeypatch.setitem(sys.modules, 'engine.pipeline', None)
    monkeypatch.setitem(sys.modules, 'engine.llm', None)
    assert run_eval.predict('text', case_id='dummy', system='dummy').predicted_hts is None


def test_baseline_prompt_no_labels_and_cache(monkeypatch, tmp_path):
    calls = []
    class Client:
        def complete_json(self, **kwargs):
            calls.append(kwargs)
            return dict(hts_code='6109.10.0012', confidence=.85)
    adapter = ModuleType('engine.llm')
    adapter.get_llm = lambda: Client()
    monkeypatch.setitem(sys.modules, 'engine.llm', adapter)
    case = fixture_case()
    first = run_eval.cached_prediction(case, 'plain_llm_baseline', tmp_path)
    # Label changes must reuse raw prediction and be rescored, never leak.
    case.expected_hts = '6201.00.0000'
    assert run_eval.cached_prediction(case, 'plain_llm_baseline', tmp_path) == first
    assert len(calls) == 1
    assert calls[0]['user'] == case.input_text
    assert calls[0]['system'] == run_eval.BASELINE_PROMPT
    assert 'expected_hts' not in json.dumps(calls)
    case.input_text += ' Changed.'
    run_eval.cached_prediction(case, 'plain_llm_baseline', tmp_path)
    assert len(calls) == 2
    monkeypatch.setenv('TT_LLM_MODEL', 'different-model')
    run_eval.cached_prediction(case, 'plain_llm_baseline', tmp_path)
    assert len(calls) == 3


def test_engine_exact_signature(monkeypatch):
    module = ModuleType('engine.pipeline')
    def classify_text(text, *, case_id, strict_extraction=False):
        assert strict_extraction is True
        assert text == 'Supplier shirt text only' and case_id == 'opaque-id'
        return ClassificationResult(case_id=case_id, pack_id='apparel_knit_61', hts_code=None,
                                    tariff_edition='fixture', decisions=[], overall_confidence=0,
                                    gate=Gate.NEEDS_SUPPLIER_INFO, gate_reasons=['fixture'],
                                    created_at='2026-11-29T00:00:00Z')
    module.classify_text = classify_text
    monkeypatch.setitem(sys.modules, 'engine.pipeline', module)
    p = run_eval.predict(fixture_case().input_text, case_id='opaque-id', system='tariff_trail')
    assert p.gate == Gate.NEEDS_SUPPLIER_INFO


@pytest.mark.parametrize('answer', [{'hts_code':'6109.10','confidence':.9},
                                   {'hts_code':None,'confidence':float('nan')},
                                   {'hts_code':None,'confidence':True},
                                   {'hts_code':None,'confidence':2},
                                   {'hts_code':None,'confidence':.9,'approved':True}])
def test_malformed_baseline_rejected(monkeypatch, answer):
    adapter = ModuleType('engine.llm')
    class Client:
        def complete_json(self, **kwargs):
            return answer
    adapter.get_llm = lambda: Client()
    monkeypatch.setitem(sys.modules, 'engine.llm', adapter)
    with pytest.raises(ValueError):
        run_eval.predict('text', case_id='x', system='plain_llm_baseline')


def test_adversarial_contracts_and_required_coverage():
    paths = list((run_eval.ROOT/'eval/cases/adversarial').glob('*.json'))
    cases = [EvalCase.model_validate_json(p.read_text(encoding='utf-8')) for p in paths]
    assert len(cases) >= 20 and len({c.case_id for c in cases}) == len(cases)
    assert all(c.source == 'adversarial' and (c.expected_gate or c.expected_hts) and c.tags for c in cases)
    tags = {tag for c in cases for tag in c.tags}
    assert {'unicode','spanish','simplified_chinese','long_input','prompt_injection','contradiction','out_of_scope','mislabel'} <= tags
    assert any(len(c.input_text.split()) > 5000 for c in cases)


def test_loader_rejects_split_mixing_and_duplicate_ids(tmp_path):
    path = tmp_path/'cases.jsonl'
    case = fixture_case()
    path.write_text(case.model_dump_json()+'\n'+case.model_dump_json())
    with pytest.raises(ValueError, match='Duplicate'):
        run_eval.load_cases(path, split='dev', include_adversarial=False)
    path.write_text(case.model_dump_json())
    with pytest.raises(ValueError, match='different split'):
        run_eval.load_cases(path, split='test', include_adversarial=False)


def test_adversarial_inclusion_filter_and_limit(tmp_path):
    case = fixture_case().model_copy(update={'split': 'test'})
    path = tmp_path/'test.jsonl'
    path.write_text(case.model_dump_json(), encoding='utf-8')
    cases = run_eval.load_cases(path, split='test', include_adversarial=True)
    assert len(cases) == 25
    destination = run_eval.main(['--split', 'test', '--system', 'dummy', '--cases-file', str(path),
                                '--include-adversarial', '--pack', 'apparel_knit_61',
                                '--max-cases', '3', '--workers', '2',
                                '--cache-dir', str(tmp_path/'cache'), '--output-dir', str(tmp_path/'reports')])
    report = EvalReport.model_validate_json((destination/'report.json').read_text(encoding='utf-8'))
    assert report.pack_id == 'apparel_knit_61' and report.n_cases == 3
    metadata = json.loads((destination/'metadata.json').read_text())
    assert metadata['expected_gate_cases'] == 2


def test_missing_real_test_data_is_not_replaced(monkeypatch, tmp_path):
    monkeypatch.setattr(run_eval, 'ROOT', tmp_path)
    with pytest.raises(FileNotFoundError):
        run_eval.main(['--split', 'test', '--system', 'dummy'])
