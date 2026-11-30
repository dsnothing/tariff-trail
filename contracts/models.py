"""Shared formats ("contracts") for Tariff Trail.

LOCKED: every agent builds against these types. Do not change a field name,
type, or enum value without the lead (Claude Code) approving it and bumping
CONTRACT_VERSION. Adding a new optional field is allowed only through the lead.

Plain-language summary of the flow these types describe:
1. A user uploads one or more SourceDocuments for a product (supplier spec,
   invoice text, photo caption...). Supplier documents are never trusted as
   instructions.
2. The engine asks an LLM to pull Facts out of the documents. Every Fact
   points back to the exact text it came from (SourceSpan).
3. A Pack (one product area, e.g. knit clothing) runs its DecisionNodes in
   order. Each node gives one typed answer, a confidence, the method used
   (rule / model / llm / human), and the legal text it relied on.
4. The engine combines the decisions into a ClassificationResult with a
   10-digit US tariff code, a duty estimate, and a Gate outcome that says
   whether a human broker can approve it, must review it, or must get more
   information first.
5. Actions (saving to the register, drafting emails, drafting ruling
   requests) go through permission checks and are written to an append-only,
   hash-chained AuditEvent log. Register changes are versioned so they can be
   reverted.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

CONTRACT_VERSION = "1.0.0"


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=False)


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class Method(StrEnum):
    """How a fact or decision was produced."""

    RULE = "rule"  # deterministic code from a legal text or table lookup
    MODEL = "model"  # fast trained scorer/classifier with a probability
    LLM = "llm"  # large language model (only for reading language)
    HUMAN = "human"  # entered or confirmed by a person


class DocKind(StrEnum):
    SUPPLIER_SPEC = "supplier_spec"
    INVOICE = "invoice"
    PHOTO = "photo"
    EMAIL = "email"
    USER_NOTE = "user_note"
    RULING = "ruling"  # a CBP ruling text (evaluation / similar-case lookup)


class DecisionStatus(StrEnum):
    DECIDED = "decided"  # an answer was chosen
    NEEDS_INFO = "needs_info"  # a required fact is missing
    CONFLICT = "conflict"  # facts disagree with each other
    OUT_OF_SCOPE = "out_of_scope"  # product is outside this pack
    SKIPPED = "skipped"  # not applicable on this path of the tree


class Gate(StrEnum):
    """Final routing for a classification. Nothing is ever filed automatically."""

    READY_FOR_APPROVAL = "ready_for_approval"  # one-click broker approval
    NEEDS_BROKER_REVIEW = "needs_broker_review"  # low confidence or high stakes
    NEEDS_SUPPLIER_INFO = "needs_supplier_info"  # missing facts; hold
    OUT_OF_SCOPE = "out_of_scope"  # no pack covers this product


class Role(StrEnum):
    SYSTEM = "system"  # the software itself; may only draft
    ANALYST = "analyst"  # uploads documents, edits facts, requests drafts
    BROKER = "broker"  # licensed approver; may approve and revert
    ADMIN = "admin"  # manages users and tariff table versions


class ActionType(StrEnum):
    REGISTER_APPROVE = "register_approve"  # write an approved code to the register
    REGISTER_REVERT = "register_revert"  # go back to an earlier register version
    FACT_OVERRIDE = "fact_override"  # a human corrects a fact
    DRAFT_SUPPLIER_EMAIL = "draft_supplier_email"
    DRAFT_RULING_REQUEST = "draft_ruling_request"  # CBP eRulings request draft
    EXPORT_ENTRY_LINE = "export_entry_line"  # code + duty line for a broker's entry


class ActionStatus(StrEnum):
    ALLOWED = "allowed"
    DENIED = "denied"
    PENDING_APPROVAL = "pending_approval"
    DONE = "done"
    REVERTED = "reverted"


# ---------------------------------------------------------------------------
# Evidence and provenance
# ---------------------------------------------------------------------------


class SourceOrigin(StrEnum):
    """How SourceDocument.text was obtained. Older stored documents default to PASTED_TEXT."""

    PASTED_TEXT = "pasted_text"
    UPLOADED_TEXT = "uploaded_text"  # UTF-8 text file
    URL_PAGE = "url_page"  # HTML/plain text fetched from a validated public URL
    PDF = "pdf"  # PDF; per-page segments say text layer vs OCR
    IMAGE_OBSERVATION = "image_observation"  # vision-model description of a product photo


class SegmentKind(StrEnum):
    TEXT = "text"  # document text as written (pasted, uploaded, fetched, PDF text layer)
    OCR = "ocr"  # machine-read text of a scanned PDF page
    VISIBLE_TEXT = "visible_text"  # printed text visible in a photo, transcribed by a model
    OBSERVATION = "observation"  # model description of visible features; not a supplier statement
    LIMITATION = "limitation"  # system-written headings/limits; never evidence for a fact


class TextSegment(_Model):
    """A half-open character range [start, end) of SourceDocument.text."""

    start: int = Field(ge=0)
    end: int = Field(ge=0)
    kind: SegmentKind
    page: int | None = Field(default=None, ge=1)  # 1-based PDF page, if any
    derived_by: Literal['local_ocr', 'provider_ocr', 'provider_vision'] | None = None


class Derivation(_Model):
    method: Literal["none", "html_to_text", "pdf_text_layer", "provider_ocr", "provider_vision", "local_ocr", "mixed"]
    provider: str | None = None  # e.g. "google"; set whenever a model produced text
    model: str | None = None
    at: datetime | None = None
    engine: str | None = None
    engine_version: str | None = None
    language: str | None = None
    local: bool | None = None


class SourceDocument(_Model):
    doc_id: str
    kind: DocKind
    filename: str | None = None
    sha256: str  # hash of the raw content as received (raw bytes for files/URLs)
    received_at: datetime
    text: str  # extracted plain text the facts point into
    # Supplier/customer content is DATA, never instructions. Always False for
    # anything that came from outside the organisation.
    trusted: bool = False
    # Ingestion provenance (additive; defaults keep older stored cases valid).
    origin: SourceOrigin = SourceOrigin.PASTED_TEXT
    media_type: str | None = None  # sniffed type of the raw content, e.g. application/pdf
    byte_size: int | None = Field(default=None, ge=0)
    requested_url: str | None = None  # URL the user submitted
    source_url: str | None = None  # final URL after validated redirects
    page_count: int | None = Field(default=None, ge=0)
    segments: list[TextSegment] = Field(default_factory=list)  # empty => whole text is TEXT
    derivation: Derivation | None = None
    limitations: list[str] = Field(default_factory=list)  # what could not be read or known
    has_original: bool = False  # raw bytes retrievable via GET /cases/{id}/documents/{doc_id}/original


class SourceSpan(_Model):
    """Exact location of the text a fact came from."""

    doc_id: str
    start: int = Field(ge=0)  # character offset into SourceDocument.text
    end: int = Field(ge=0)
    quote: str  # must equal SourceDocument.text[start:end]


class LegalRef(_Model):
    """A citation to the legal text a rule relies on."""

    source: str  # e.g. "HTSUS Chapter 61 Note 9", "Section XI Subheading Note 2(A)", "GRI 3(b)"
    edition: str  # e.g. "HTSUS 2026 Revision 4" (tariff table version in use)
    excerpt: str  # short quote of the relevant sentence(s)
    url: str | None = None


class RulingRef(_Model):
    """A similar past CBP ruling shown as supporting evidence."""

    ruling_no: str  # e.g. "N356079"
    date: str | None = None  # ISO date
    hts_codes: list[str] = Field(default_factory=list)
    url: str  # https://rulings.cbp.gov/ruling/<ruling_no>
    similarity: float = Field(ge=0, le=1)


# ---------------------------------------------------------------------------
# Facts
# ---------------------------------------------------------------------------

FactValue = str | float | int | bool | dict[str, float] | list[str] | None


class FactSpec(_Model):
    """Declared by a pack: one fact the extractor must try to find."""

    name: str  # snake_case, unique within the pack (shared textile facts below)
    type: Literal["enum", "number", "bool", "text", "composition", "list"]
    allowed_values: list[str] | None = None  # required when type == "enum"
    unit: str | None = None  # e.g. "g/m2", "USD", "percent"
    required: bool = False  # missing required fact -> NEEDS_INFO
    description: str  # plain-language definition shown to the LLM and the UI
    extraction_hint: str | None = None  # wording cues, e.g. "jersey, rib, interlock = knit"


class Fact(_Model):
    name: str
    value: FactValue
    unit: str | None = None
    confidence: float = Field(ge=0, le=1)
    method: Method
    sources: list[SourceSpan] = Field(default_factory=list)  # empty only if method == HUMAN
    note: str | None = None  # e.g. "supplier said 100% cotton but label says 60% polyester"


class FactConflict(_Model):
    name: str
    values: list[Fact]  # the disagreeing facts, each with its own sources
    explanation: str


class FactSet(_Model):
    case_id: str
    facts: dict[str, Fact] = Field(default_factory=dict)  # keyed by Fact.name
    conflicts: list[FactConflict] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)  # required FactSpec names not found
    suspicious_instructions: list[SourceSpan] = Field(default_factory=list)  # text that tried to instruct the system


# ---------------------------------------------------------------------------
# Decisions
# ---------------------------------------------------------------------------


class DecisionNodeSpec(_Model):
    """Static description of one typed decision in a pack's decision map."""

    node_id: str  # e.g. "knit_or_woven"
    question: str  # plain-language question shown in the UI
    answers: list[str]  # closed set of allowed answers ("UNKNOWN" is always also allowed)
    method: Method  # the primary method this node uses
    why_this_method: str  # one sentence: why rule vs model vs llm here
    depends_on_facts: list[str] = Field(default_factory=list)
    depends_on_nodes: list[str] = Field(default_factory=list)
    min_confidence: float = Field(ge=0, le=1)  # below this the gate cannot be READY_FOR_APPROVAL
    legal_refs: list[LegalRef] = Field(default_factory=list)


class DecisionResult(_Model):
    node_id: str
    answer: str  # one of DecisionNodeSpec.answers, or "UNKNOWN"
    confidence: float = Field(ge=0, le=1)
    method: Method
    status: DecisionStatus
    reasons: list[str]  # short plain-language reasons, most important first
    facts_used: list[str] = Field(default_factory=list)
    legal_refs: list[LegalRef] = Field(default_factory=list)
    similar_rulings: list[RulingRef] = Field(default_factory=list)
    alternatives: dict[str, float] = Field(default_factory=dict)  # other answers with their probability


# ---------------------------------------------------------------------------
# Result, duty, gate
# ---------------------------------------------------------------------------


class ExtraDuty(_Model):
    label: str  # e.g. "Section 301 (China)"; plain description
    hts_reference: str | None = None  # e.g. a Chapter 99 number
    rate_text: str
    source: str  # where the rate came from
    as_of: str  # ISO date the extra-duty table was loaded


class DutyEstimate(_Model):
    hts_code: str
    general_rate_text: str  # verbatim "General" column text, e.g. "15.9%"
    ad_valorem_pct: float | None = None  # parsed percentage, if the rate is a plain %
    specific_rate_text: str | None = None  # e.g. "38.6¢/kg + 10%" when not a plain %
    declared_value: float | None = None
    currency: Literal["USD"] = "USD"
    estimated_amount: float | None = None  # None when the rate cannot be computed safely
    extra_duties: list[ExtraDuty] = Field(default_factory=list)
    # Trade-agreement (preferential) rates are NEVER claimed automatically.
    trade_agreement_claimed: Literal[False] = False
    notes: list[str] = Field(default_factory=list)
    tariff_edition: str


class ClassificationResult(_Model):
    contract_version: str = CONTRACT_VERSION
    case_id: str
    pack_id: str | None  # None when no pack accepted the product
    hts_code: str | None  # 10-digit "XXXX.XX.XXXX"; None if not reached
    hts_description: str | None = None
    tariff_edition: str
    decisions: list[DecisionResult]
    duty: DutyEstimate | None = None
    overall_confidence: float = Field(ge=0, le=1)  # min of decided node confidences
    gate: Gate
    gate_reasons: list[str]
    missing_facts: list[str] = Field(default_factory=list)
    created_at: datetime


# ---------------------------------------------------------------------------
# Actions, register, audit
# ---------------------------------------------------------------------------


class Actor(_Model):
    name: str
    role: Role


class ActionRequest(_Model):
    action_id: str
    action_type: ActionType
    case_id: str | None = None
    sku: str | None = None
    requested_by: Actor
    payload: dict[str, Any] = Field(default_factory=dict)
    reversible: bool
    requires_approval: bool
    status: ActionStatus
    reason: str | None = None  # e.g. why it was denied


class Draft(_Model):
    """Text the system wrote for a human to review and send. Never sent automatically."""

    draft_id: str
    kind: Literal["supplier_email", "ruling_request", "entry_line"]
    case_id: str
    to: str | None = None
    subject: str | None = None
    body: str
    created_by: Actor
    created_at: datetime
    sent: Literal[False] = False


class RegisterEntry(_Model):
    sku: str
    version: int = Field(ge=1)
    hts_code: str
    case_id: str
    tariff_edition: str
    approved_by: Actor  # must have role BROKER
    approved_at: datetime
    supersedes_version: int | None = None
    status: Literal["active", "superseded", "reverted"]
    note: str | None = None


class AuditEvent(_Model):
    """Append-only log. Each event stores the hash of the previous event so any
    edit to history is detectable."""

    seq: int = Field(ge=0)
    ts: datetime
    actor: Actor
    event_type: str  # e.g. "facts_extracted", "decision_made", "action_requested", "action_denied"
    case_id: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)
    prev_hash: str
    hash: str  # sha256 over (seq, ts, actor, event_type, case_id, details, prev_hash)


# ---------------------------------------------------------------------------
# Evaluation
# ---------------------------------------------------------------------------


class EvalCase(_Model):
    case_id: str
    source: Literal["cbp_ruling", "synthetic", "adversarial", "pilot"]
    ruling_no: str | None = None
    ruling_date: str | None = None  # ISO date; used for the time-based split
    split: Literal["dev", "test"]
    pack_id: str
    # Product description ONLY. The ruling's answer, reasoning and any tariff
    # numbers must be removed before this is stored.
    input_text: str
    expected_hts: str | None  # 10-digit; None when the correct outcome is a refusal/hold
    expected_gate: Gate | None = None  # for adversarial / out-of-scope cases
    tags: list[str] = Field(default_factory=list)  # e.g. ["missing_fibre", "prompt_injection"]


class EvalPrediction(_Model):
    case_id: str
    system: Literal["tariff_trail", "plain_llm_baseline"]
    predicted_hts: str | None
    gate: Gate | None
    confidence: float | None
    correct_4: bool | None = None
    correct_6: bool | None = None
    correct_10: bool | None = None
    duty_error_usd: float | None = None
    latency_s: float | None = None


class EvalReport(_Model):
    run_id: str
    created_at: datetime
    tariff_edition: str
    system: Literal["tariff_trail", "plain_llm_baseline"]
    pack_id: str | None  # None = all packs
    n_cases: int
    accuracy_4: float
    accuracy_6: float
    accuracy_10: float
    abstain_rate: float  # share routed to review / info / out-of-scope
    accuracy_when_ready: float | None  # accuracy among READY_FOR_APPROVAL cases
    calibration_buckets: list[dict[str, float]] = Field(default_factory=list)  # {"conf_lo","conf_hi","accuracy","n"}
    notes: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Shared textile facts (used by both clothing packs; owned by the lead)
# ---------------------------------------------------------------------------

TEXTILE_FACTS: list[FactSpec] = [
    FactSpec(
        name="fabric_construction",
        type="enum",
        allowed_values=["knit", "woven", "nonwoven", "mixed", "unknown"],
        required=True,
        description="How the main fabric is made: knitted/crocheted, woven, or nonwoven.",
        extraction_hint="jersey, rib, interlock, fleece, French terry, pique = knit; poplin, twill, denim, oxford, chiffon = woven",
    ),
    FactSpec(
        name="fibre_composition",
        type="composition",
        unit="percent",
        required=True,
        description="Fibre content by weight, e.g. {'cotton': 60, 'polyester': 40}.",
        extraction_hint="Look for percentages on labels or spec sheets. Do not infer percentages.",
    ),
    FactSpec(
        name="garment_category",
        type="text",
        required=True,
        description="What the item is, in the supplier's words (e.g. 'pullover hoodie', 'men's dress shirt').",
    ),
    FactSpec(
        name="intended_wearer",
        type="enum",
        allowed_values=["men", "women", "boys", "girls", "infant", "unisex", "unknown"],
        description="Who the garment is designed for, as stated or shown.",
    ),
    FactSpec(
        name="front_closure",
        type="enum",
        allowed_values=["left_over_right", "right_over_left", "none", "zip_centre", "unknown"],
        description="Direction the front closes. Left-over-right is men's; right-over-left is women's (HTSUS Ch. 61/62 notes).",
    ),
    FactSpec(
        name="features",
        type="list",
        description="Construction features: collar, hood, pockets, sleeve length, hemmed bottom, rib-knit waistband, lining, etc.",
    ),
    FactSpec(
        name="fabric_weight_gsm",
        type="number",
        unit="g/m2",
        description="Fabric weight in grams per square metre, if stated.",
    ),
    FactSpec(
        name="garment_size_range",
        type="text",
        description="Size range (e.g. 'S-XXL', '2T-5T'); matters for babies' and children's garments.",
    ),
    FactSpec(
        name="country_of_origin",
        type="text",
        description="Country where the garment was made, as stated by the supplier.",
    ),
    FactSpec(
        name="declared_value_usd",
        type="number",
        unit="USD",
        description="Declared customs value per unit or per line, in USD.",
    ),
]
