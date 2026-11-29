"""Metrics use all selected cases; holds never count as code matches."""
from datetime import datetime, timezone
import math

from contracts import hts_prefix_match
from contracts.models import EvalCase, EvalPrediction, EvalReport, Gate

BANDS = ((0, .5), (.5, .7), (.7, .85), (.85, .95), (.95, 1.0))


def duty_error_usd(predicted_amount, expected_amount, declared_value):
    """Absolute USD error, only with an explicit value and reference duty.

    EvalCase currently carries neither value nor reference duty. Do not infer
    either from held-out text or invent a rate from the expected code.
    """
    if any(x is None for x in (predicted_amount, expected_amount, declared_value)):
        return None
    if any(not math.isfinite(x) or x < 0 for x in
           (predicted_amount, expected_amount, declared_value)):
        raise ValueError("Duty amounts and declared value must be finite and nonnegative")
    return abs(predicted_amount - expected_amount)


def score_prediction(case: EvalCase, prediction: EvalPrediction) -> EvalPrediction:
    if case.case_id != prediction.case_id:
        raise ValueError("Case and prediction IDs differ")
    if prediction.confidence is not None and (
        not math.isfinite(prediction.confidence) or not 0 <= prediction.confidence <= 1
    ):
        raise ValueError("Confidence must be finite and in [0, 1]")
    gate = prediction.gate
    if prediction.system == "plain_llm_baseline":
        gate = (Gate.READY_FOR_APPROVAL if prediction.confidence is not None
                and prediction.confidence >= .85 else Gate.NEEDS_BROKER_REVIEW)
    scores = {
        f"correct_{digits}": bool(case.expected_hts and prediction.predicted_hts
                                 and gate == Gate.READY_FOR_APPROVAL
                                 and hts_prefix_match(case.expected_hts, prediction.predicted_hts, digits))
        for digits in (4, 6, 10)
    }
    return prediction.model_copy(update={"gate": gate, **scores})


def build_report(cases: list[EvalCase], predictions: list[EvalPrediction], *,
                 run_id: str, system: str, tariff_edition: str = "unknown",
                 pack_id: str | None = None, notes: list[str] | None = None) -> EvalReport:
    ids = [c.case_id for c in cases]
    if len(set(ids)) != len(ids) or len(predictions) != len(cases):
        raise ValueError("Cases must be unique and have exactly one prediction each")
    by_id = {p.case_id: p for p in predictions}
    if set(by_id) != set(ids) or any(p.system != system for p in predictions):
        raise ValueError("Prediction IDs or systems do not match this run")
    scored = [score_prediction(c, by_id[c.case_id]) for c in cases]
    ready = [p for p in scored if p.gate == Gate.READY_FOR_APPROVAL]
    def accuracy(rows, digits=10):
        return sum(bool(getattr(p, f"correct_{digits}")) for p in rows) / len(rows) if rows else 0.0
    buckets = []
    for lo, hi in BANDS:
        rows = [p for p in scored if p.confidence is not None
                and lo <= p.confidence and (p.confidence < hi or hi == 1 and p.confidence <= hi)]
        buckets.append(dict(conf_lo=lo, conf_hi=hi, accuracy=accuracy(rows), n=len(rows)))
    return EvalReport(
        run_id=run_id, created_at=datetime.now(timezone.utc), tariff_edition=tariff_edition,
        system=system, pack_id=pack_id, n_cases=len(scored),
        accuracy_4=accuracy(scored, 4), accuracy_6=accuracy(scored, 6),
        accuracy_10=accuracy(scored), abstain_rate=1 - len(ready) / len(scored) if scored else 0,
        accuracy_when_ready=accuracy(ready) if ready else None, calibration_buckets=buckets,
        notes=list(notes or []) + [
            "Code accuracy uses all selected cases; abstentions and cases without code labels count as incorrect.",
            "Calibration accuracy uses the same abstention-aware 10-digit score; empty buckets have n=0.",
            "Duty error is unscored: EvalCase has no declared value or expected-duty fields.",
        ],
    )
