"""Generate JSON Schemas and example fixtures from the locked contracts.

Run from the repo root:
    python -m contracts.build_artifacts

Outputs:
    contracts/schemas/*.schema.json   -- for the web UI and any non-Python code
    contracts/fixtures/*.json         -- valid example data every agent can build against
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from contracts import normalize_hts
from data.hts_table import load_table
from contracts.models import (
    Actor,
    AuditEvent,
    ClassificationResult,
    DecisionNodeSpec,
    DecisionResult,
    DecisionStatus,
    DocKind,
    Draft,
    DutyEstimate,
    EvalCase,
    EvalReport,
    Fact,
    FactSet,
    Gate,
    LegalRef,
    Method,
    RegisterEntry,
    Role,
    RulingRef,
    SourceDocument,
    SourceSpan,
)

ROOT = Path(__file__).resolve().parent
EDITION = load_table().edition
NOW = datetime(2026, 11, 29, 7, 0, tzinfo=timezone.utc)

SCHEMA_MODELS = [
    SourceDocument,
    FactSet,
    DecisionNodeSpec,
    ClassificationResult,
    RegisterEntry,
    AuditEvent,
    EvalCase,
    EvalReport,
    Draft,
]


def span(doc: SourceDocument, quote: str) -> SourceSpan:
    start = doc.text.index(quote)
    return SourceSpan(doc_id=doc.doc_id, start=start, end=start + len(quote), quote=quote)


def example() -> dict[str, object]:
    text = (
        "Style TS-204 Men's crew neck tee. 100% cotton single jersey, 180 gsm. "
        "Short hemmed sleeves, hemmed bottom, no pockets. Colour: heather navy. "
        "Sizes S-XXL. Made in Vietnam. FOB value USD 4.10 per piece."
    )
    doc = SourceDocument(
        doc_id="doc_1",
        kind=DocKind.SUPPLIER_SPEC,
        filename="TS-204_spec.pdf",
        sha256="0" * 64,
        received_at=NOW,
        text=text,
        trusted=False,
    )
    facts = FactSet(
        case_id="case_example_1",
        facts={
            "fabric_construction": Fact(
                name="fabric_construction", value="knit", confidence=0.97, method=Method.LLM,
                sources=[span(doc, "single jersey")],
                note="'Jersey' is a knitted fabric.",
            ),
            "fibre_composition": Fact(
                name="fibre_composition", value={"cotton": 100.0}, unit="percent", confidence=0.99,
                method=Method.LLM, sources=[span(doc, "100% cotton")],
            ),
            "garment_category": Fact(
                name="garment_category", value="crew neck tee", confidence=0.98, method=Method.LLM,
                sources=[span(doc, "Men's crew neck tee")],
            ),
            "intended_wearer": Fact(
                name="intended_wearer", value="men", confidence=0.95, method=Method.LLM,
                sources=[span(doc, "Men's")],
            ),
            "features": Fact(
                name="features", value=["crew_neck", "short_hemmed_sleeves", "hemmed_bottom", "no_pockets"],
                confidence=0.95, method=Method.LLM,
                sources=[span(doc, "Short hemmed sleeves, hemmed bottom, no pockets")],
            ),
            "fabric_weight_gsm": Fact(
                name="fabric_weight_gsm", value=180, unit="g/m2", confidence=0.99, method=Method.LLM,
                sources=[span(doc, "180 gsm")],
            ),
            "country_of_origin": Fact(
                name="country_of_origin", value="Vietnam", confidence=0.99, method=Method.LLM,
                sources=[span(doc, "Made in Vietnam")],
            ),
            "declared_value_usd": Fact(
                name="declared_value_usd", value=4.10, unit="USD", confidence=0.95, method=Method.LLM,
                sources=[span(doc, "USD 4.10 per piece")],
            ),
        },
    )
    note9 = LegalRef(
        source="HTSUS Chapter 61, Note on men's/women's garments",
        edition=EDITION,
        excerpt="Garments which cannot be identified as either men's or boys' garments or as women's or girls' garments are to be classified in the headings covering women's or girls' garments.",
        url="https://hts.usitc.gov/",
    )
    fibre_note = LegalRef(
        source="Section XI, Subheading Note 2(A)",
        edition=EDITION,
        excerpt="Products ... consisting of two or more textile materials are to be classified as if consisting wholly of that one textile material which is selected under Note 2 to this section ...",
        url="https://hts.usitc.gov/",
    )
    decisions = [
        DecisionResult(node_id="scope", answer="apparel_knit_61", confidence=0.97, method=Method.RULE,
                       status=DecisionStatus.DECIDED, reasons=["Garment made of knit fabric (jersey)."],
                       facts_used=["fabric_construction", "garment_category"]),
        DecisionResult(node_id="garment_heading", answer="6109", confidence=0.93, method=Method.RULE,
                       status=DecisionStatus.DECIDED,
                       reasons=["Crew neck, short hemmed sleeves, no collar or front opening: a T-shirt."],
                       facts_used=["garment_category", "features"],
                       similar_rulings=[RulingRef(ruling_no="N356079", date="2025-12-15",
                                                  hts_codes=["6106.10.0010", "6110.20.2079"],
                                                  url="https://rulings.cbp.gov/ruling/N356079", similarity=0.61)]),
        DecisionResult(node_id="wearer", answer="men_or_boys", confidence=0.95, method=Method.RULE,
                       status=DecisionStatus.DECIDED, reasons=["Supplier states men's."],
                       facts_used=["intended_wearer"], legal_refs=[note9]),
        DecisionResult(node_id="fibre", answer="cotton", confidence=0.99, method=Method.RULE,
                       status=DecisionStatus.DECIDED, reasons=["Cotton is 100% of the fibre weight."],
                       facts_used=["fibre_composition"], legal_refs=[fibre_note]),
        DecisionResult(node_id="statistical_line", answer="6109.10.0012", confidence=0.9, method=Method.RULE,
                       status=DecisionStatus.DECIDED,
                       reasons=["Not all-white and not thermal, so 'Other T-shirts', men's."],
                       facts_used=["features", "intended_wearer"]),
    ]
    duty = DutyEstimate(
        hts_code=normalize_hts("6109.10.00.12"),
        general_rate_text="16.5%",
        ad_valorem_pct=16.5,
        declared_value=4.10,
        estimated_amount=round(4.10 * 0.165, 4),
        notes=["Rate inherited from parent line 6109.10.00.", "Trade-agreement rates are never claimed automatically."],
        tariff_edition=EDITION,
    )
    result = ClassificationResult(
        case_id="case_example_1",
        pack_id="apparel_knit_61",
        hts_code="6109.10.0012",
        hts_description="T-shirts, knitted, of cotton, men's, other T-shirts",
        tariff_edition=EDITION,
        decisions=decisions,
        duty=duty,
        overall_confidence=min(d.confidence for d in decisions),
        gate=Gate.READY_FOR_APPROVAL,
        gate_reasons=["All decisions above their confidence thresholds.", "Duty at stake per unit is low."],
        created_at=NOW,
    )
    broker = Actor(name="demo-broker", role=Role.BROKER)
    register = RegisterEntry(
        sku="TS-204", version=1, hts_code="6109.10.0012", case_id="case_example_1",
        tariff_edition=EDITION, approved_by=broker, approved_at=NOW, status="active",
    )
    return {
        "source_document": doc.model_dump(mode="json"),
        "fact_set": facts.model_dump(mode="json"),
        "classification_result": result.model_dump(mode="json"),
        "register_entry": register.model_dump(mode="json"),
    }


def main() -> None:
    schemas = ROOT / "schemas"
    fixtures = ROOT / "fixtures"
    schemas.mkdir(exist_ok=True)
    fixtures.mkdir(exist_ok=True)
    for model in SCHEMA_MODELS:
        (schemas / f"{model.__name__}.schema.json").write_text(
            json.dumps(model.model_json_schema(), indent=2), encoding="utf-8"
        )
    for name, data in example().items():
        (fixtures / f"example_{name}.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"wrote {len(SCHEMA_MODELS)} schemas and {len(example())} fixtures")


if __name__ == "__main__":
    main()
