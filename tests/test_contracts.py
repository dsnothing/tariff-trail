"""Contract checks every agent must keep green: python -m pytest tests/test_contracts.py"""

import json
from pathlib import Path

import pytest

from contracts import hts_prefix_match, normalize_hts
from contracts.models import ClassificationResult, FactSet, RegisterEntry, SourceDocument, TEXTILE_FACTS

FIX = Path(__file__).resolve().parents[1] / "contracts" / "fixtures"


def test_normalize_hts():
    assert normalize_hts("6109.10.00.12") == "6109.10.0012"
    assert normalize_hts("6109.10.0012") == "6109.10.0012"
    assert normalize_hts("610910") == "6109.10"
    with pytest.raises(ValueError):
        normalize_hts("61")


def test_prefix_match():
    assert hts_prefix_match("6109.10.0012", "6109.10.00.40", 6)
    assert not hts_prefix_match("6109.10.0012", "6109.90.1007", 6)


@pytest.mark.parametrize(
    "name,model",
    [
        ("source_document", SourceDocument),
        ("fact_set", FactSet),
        ("classification_result", ClassificationResult),
        ("register_entry", RegisterEntry),
    ],
)
def test_fixtures_validate(name, model):
    data = json.loads((FIX / f"example_{name}.json").read_text(encoding="utf-8"))
    model.model_validate(data)


def test_spans_match_document_text():
    doc = SourceDocument.model_validate_json((FIX / "example_source_document.json").read_text(encoding="utf-8"))
    facts = FactSet.model_validate_json((FIX / "example_fact_set.json").read_text(encoding="utf-8"))
    for fact in facts.facts.values():
        for s in fact.sources:
            assert doc.text[s.start : s.end] == s.quote, fact.name


def test_textile_fact_names_unique():
    names = [f.name for f in TEXTILE_FACTS]
    assert len(names) == len(set(names))
