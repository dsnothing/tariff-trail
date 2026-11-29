import json
import re
from pathlib import Path
from contracts.models import EvalCase
from data.hts_table import load_table
from data.scripts.parse_rulings import LEAK

ROOT = Path(__file__).resolve().parents[2] / 'data' / 'processed'


def test_full_processed_set_has_no_leakage():
    path = ROOT / 'rulings.jsonl'
    assert path.exists()
    records = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]
    assert records
    assert len({r['ruling_no'] for r in records}) == len(records)
    for record in records:
        assert not LEAK.search(record['facts_text']), record['ruling_no']
        assert not re.search(r'\b(?:heading|subheading|classified|HTSUS)\b',record['facts_text'],re.I)
        assert not re.search(r'\b\d{4}(?:\.\d{2,4})+\b',record['facts_text'])


def test_eval_contracts_split_and_integrity():
    table = load_table(); inputs = set(); ids = set(); sizes = []
    for split in ('dev','test'):
        path = ROOT / f'eval_cases_{split}.jsonl'
        assert path.exists()
        rows = path.read_text(encoding='utf-8').splitlines(); sizes.append(len(rows))
        for line in rows:
            case = EvalCase.model_validate_json(line)
            assert case.split == split
            assert (case.ruling_date >= '2025-01-01') == (split=='test')
            assert len(case.expected_hts.replace('.', '')) == 10
            assert table.get(case.expected_hts)
            assert not LEAK.search(case.input_text)
            assert case.case_id not in ids
            assert case.input_text.casefold() not in inputs
            ids.add(case.case_id); inputs.add(case.input_text.casefold())
    assert sum(sizes) > 0
