"""Run with python -m eval.run_eval. Dummy mode never imports engine modules."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import time
import uuid

from contracts import normalize_hts
from contracts.models import ClassificationResult, EvalCase, EvalPrediction, Gate
from data.hts_table import load_table
from eval.metrics import build_report, score_prediction

ROOT = Path(__file__).resolve().parents[1]
BASELINE_PROMPT = (Path(__file__).with_name("baseline_prompt.md")).read_text(encoding="utf-8").strip()
BASELINE_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["hts_code", "confidence"], "properties": {
        "hts_code": {"type": ["string", "null"], "pattern": r"^\d{4}\.\d{2}\.\d{4}$"},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
    },
}


def code_or_none(value):
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("HTS code must be a string or null")
    code = normalize_hts(value)
    if len(code.replace(".", "")) != 10:
        raise ValueError("Expected a 10-digit code")
    return code


def predict(text: str, *, case_id: str, system: str) -> EvalPrediction:
    """Only text and an opaque ID cross the engine/adapter boundary, never labels."""
    started = time.perf_counter()
    contract_system = "tariff_trail" if system == "dummy" else system
    if system == "dummy":
        code, confidence, gate = None, 0.0, Gate.NEEDS_SUPPLIER_INFO
    elif system == "tariff_trail":
        from engine.pipeline import classify_text
        result = ClassificationResult.model_validate(classify_text(text, case_id=case_id, strict_extraction=True))
        code, confidence, gate = code_or_none(result.hts_code), result.overall_confidence, result.gate
    else:
        from engine.llm import get_llm
        answer = get_llm().complete_json(system=BASELINE_PROMPT, user=text,
                                         json_schema=BASELINE_SCHEMA, max_tokens=2000)
        if not isinstance(answer, dict) or set(answer) != {"hts_code", "confidence"}:
            raise ValueError("Baseline response must contain exactly hts_code and confidence")
        confidence = answer["confidence"]
        if isinstance(confidence, bool) or not isinstance(confidence, (float, int)) or not math.isfinite(confidence) or not 0 <= confidence <= 1:
            raise ValueError("Invalid baseline confidence")
        code = code_or_none(answer["hts_code"])
        gate = Gate.READY_FOR_APPROVAL if confidence >= .85 else Gate.NEEDS_BROKER_REVIEW
    return EvalPrediction(case_id=case_id, system=contract_system, predicted_hts=code,
                          confidence=confidence, gate=gate, latency_s=time.perf_counter() - started)


def cache_provenance() -> dict:
    """Fingerprint inference dependencies, without reading cases or credentials.

    Hash source bytes rather than mtimes or a Git HEAD (the checkout may contain
    uncommitted fixes). Legal-note bytes affect pack decisions as well as code.
    """
    paths = set()
    for folder in ('engine', 'packs', 'contracts'):
        paths.update((ROOT / folder).rglob('*.py'))
    paths.update(p for p in (ROOT / 'data/raw/notes').rglob('*') if p.is_file())
    paths.update(ROOT / p for p in ('data/hts_table.py', 'eval/run_eval.py', 'eval/metrics.py'))
    files = {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
             for p in sorted(paths)}
    return {
        'version': 'eval-v2-strict-extraction',
        'tariff_edition': load_table().edition,
        'source_sha256': hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest(),
        'files_sha256': files,
        'baseline_prompt_sha256': hashlib.sha256(BASELINE_PROMPT.encode()).hexdigest(),
        'baseline_schema_sha256': hashlib.sha256(json.dumps(BASELINE_SCHEMA, sort_keys=True).encode()).hexdigest(),
        'provider': os.environ.get('TT_LLM_PROVIDER'),
        'model': os.environ.get('TT_LLM_MODEL'),
    }


def cached_prediction(case: EvalCase, system: str, cache_dir: Path, *, provenance: dict | None = None) -> EvalPrediction:
    # Labels are absent. Failed strict extraction raises before any cache write.
    provenance = cache_provenance() if provenance is None else provenance
    key_data = [provenance, system, case.case_id, hashlib.sha256(case.input_text.encode()).hexdigest()]
    key = hashlib.sha256(json.dumps(key_data).encode()).hexdigest()
    path = cache_dir / system / f"{key}.json"
    if path.exists():
        prediction = EvalPrediction.model_validate_json(path.read_text(encoding="utf-8"))
        if prediction.case_id != case.case_id or prediction.system != ("tariff_trail" if system == "dummy" else system):
            raise ValueError("Invalid cache identity")
        return prediction
    prediction = predict(case.input_text, case_id=case.case_id, system=system)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(f".{uuid.uuid4().hex}.tmp")
    temp.write_text(prediction.model_dump_json() + "\n", encoding="utf-8")
    temp.replace(path)
    return prediction


def load_cases(path: Path, *, split: str, include_adversarial: bool) -> list[EvalCase]:
    cases = [EvalCase.model_validate_json(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if any(c.split != split for c in cases):
        raise ValueError("Input file contains cases from a different split")
    if include_adversarial:
        cases += [EvalCase.model_validate_json(p.read_text(encoding="utf-8"))
                  for p in sorted((ROOT / "eval/cases/adversarial").glob("*.json"))
                  if json.loads(p.read_text(encoding="utf-8"))["split"] == split]
    if len({c.case_id for c in cases}) != len(cases):
        raise ValueError("Duplicate case IDs")
    return cases


def positive_int(value):
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("Must be positive")
    return number


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=["dev", "test"], required=True)
    parser.add_argument("--system", choices=["tariff_trail", "plain_llm_baseline", "dummy"], required=True)
    parser.add_argument("--pack")
    parser.add_argument("--max-cases", type=positive_int)
    parser.add_argument("--workers", type=positive_int, default=4)
    parser.add_argument("--include-adversarial", action="store_true")
    parser.add_argument("--cases-file", type=Path, help="Explicit EvalCase JSONL fixture or dataset")
    parser.add_argument("--cache-dir", type=Path, default=ROOT / "eval/cache")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "eval/reports")
    args = parser.parse_args(argv)
    path = args.cases_file or ROOT / f"data/processed/eval_cases_{args.split}.jsonl"
    notes = []
    if not path.exists() and args.system == "dummy" and args.cases_file is None and args.split == "dev":
        path = ROOT / "eval/cases/synthetic_dev.jsonl"
        notes.append("SYNTHETIC HARNESS FIXTURES: real dev dataset unavailable; no real evaluation counts.")
    cases = load_cases(path, split=args.split, include_adversarial=args.include_adversarial)
    if args.pack:
        cases = [c for c in cases if c.pack_id == args.pack]
    cases = cases[:args.max_cases]
    if not cases:
        raise ValueError("No cases selected; refusing to write an empty evaluation")
    if args.system == "dummy":
        notes.append("DUMMY HARNESS ONLY — NOT MODEL PERFORMANCE. Contract system tariff_trail is a placeholder for dummy.")
    if any(c.source != "cbp_ruling" for c in cases):
        notes.append("Includes synthetic/adversarial/pilot cases; do not describe this as a CBP-only benchmark.")
    provenance = cache_provenance()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        predictions = list(pool.map(lambda c: cached_prediction(c, args.system, args.cache_dir, provenance=provenance), cases))
    predictions = [score_prediction(c, p) for c, p in zip(cases, predictions)]
    run_id = f"{args.system}-{datetime.now(timezone.utc):%Y%m%dT%H%M%S}-{uuid.uuid4().hex[:8]}"
    report = build_report(cases, predictions, run_id=run_id,
                          system="tariff_trail" if args.system == "dummy" else args.system,
                          pack_id=args.pack, notes=notes, tariff_edition=provenance['tariff_edition'])
    gate_cases = [(c, p) for c, p in zip(cases, predictions) if c.expected_gate is not None]
    metadata = {"requested_system": args.system, "dummy": args.system == "dummy",
                "dataset_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "selected_sources": {s: sum(c.source == s for c in cases) for s in sorted({c.source for c in cases})},
                "expected_gate_cases": len(gate_cases),
                "expected_gate_correct": sum(c.expected_gate == p.gate for c, p in gate_cases),
                "cache_provenance": provenance,
                "cache_note": "Content fingerprints invalidate engine, pack, legal-note, tariff and prompt changes; failed extraction is not cached."}
    destination = args.output_dir / run_id
    destination.mkdir(parents=True)
    (destination / "predictions.jsonl").write_text("".join(p.model_dump_json() + "\n" for p in predictions), encoding="utf-8")
    (destination / "report.json").write_text(report.model_dump_json(indent=2) + "\n", encoding="utf-8")
    (destination / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    rows = [("Cases", str(report.n_cases))] + [(label, "unavailable" if value is None else f"{value:.1%}") for label, value in [
        ("4-digit accuracy", report.accuracy_4), ("6-digit accuracy", report.accuracy_6),
        ("10-digit accuracy", report.accuracy_10), ("Abstain rate", report.abstain_rate),
        ("Accuracy when ready", report.accuracy_when_ready)]]
    summary = ("# DUMMY HARNESS ONLY — NOT MODEL PERFORMANCE\n" if args.system == "dummy" else "# Evaluation summary\n")
    summary += "\n| Measure | Result |\n|---|---|\n" + "".join(f"| {label} | {value} |\n" for label, value in rows)
    summary += f"\nExpected-gate checks: {metadata['expected_gate_correct']}/{len(gate_cases)}.\n"
    summary += "\n" + "\n".join(report.notes) + "\n"
    (destination / "summary.md").write_text(summary, encoding="utf-8")
    print(f"{'DUMMY HARNESS ONLY: ' if args.system == 'dummy' else ''}report written to {destination}")
    return destination


if __name__ == "__main__":
    main()
