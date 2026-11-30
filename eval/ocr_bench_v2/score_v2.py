"""Score the REAL Tariff Trail OCR engine against the FRESH validation set v2 (same locked metric and scorer logic as v1).

    .venv/Scripts/python eval/ocr_bench_v2/score_v2.py --label <name>            # after the Overseer commits MANIFEST.json + truth/
    .venv/Scripts/python eval/ocr_bench_v2/score_v2.py --check-only [--allow-uncommitted]   # integrity + overlap check, never calls the engine

Thin wrapper: it loads eval/ocr_bench/score.py unchanged (Checkpoint/--resume, PDF page-by-position mapping, network block, locked
metric from eval/ocr_bench/ocrbench_metrics.py) and re-points its HERE / RESULTS / git-freeze paths at eval/ocr_bench_v2.
Nothing in eval/ocr_bench is modified. The v2 copy of ocrbench_metrics.py must be byte-identical to v1's (checked on every run).
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
V1 = HERE.parent / "ocr_bench"
ROOT = HERE.parents[1]


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def load_v1_scorer():
    spec = importlib.util.spec_from_file_location("ocr_bench_score_v1", V1 / "score.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["ocr_bench_score_v1"] = mod
    spec.loader.exec_module(mod)  # inserts V1 into sys.path and imports the v1 ocrbench_metrics
    return mod


def metrics_identical(S) -> str:
    v1m, v2m = (V1 / "ocrbench_metrics.py").read_bytes(), (HERE / "ocrbench_metrics.py").read_bytes()
    if v1m != v2m:
        raise SystemExit("REFUSING: eval/ocr_bench_v2/ocrbench_metrics.py is not byte-identical to eval/ocr_bench/ocrbench_metrics.py")
    if Path(S.M.__file__).resolve() != (V1 / "ocrbench_metrics.py").resolve():
        raise SystemExit(f"REFUSING: scorer resolved metrics from {S.M.__file__}, expected the v1 file")
    return sha(v1m)


def v2_git_state(S):
    def g(*a):
        return subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True)
    rel = "eval/ocr_bench_v2/MANIFEST.json"
    tracked = g("ls-files", "--error-unmatch", rel).returncode == 0
    dirty = g("status", "--porcelain", "--", rel, "eval/ocr_bench_v2/truth").stdout.strip()
    head = g("rev-parse", "HEAD").stdout.strip()
    return {"head": head, "manifest_tracked": tracked, "manifest_or_truth_uncommitted_changes": bool(dirty)}


def overlap_report(S, man) -> dict:
    """Independent re-check of the v1/v2 overlap straight from the two manifests + truth files (no build code involved)."""
    v1 = json.loads((V1 / "MANIFEST.json").read_text(encoding="utf-8"))

    def pairs(m):
        out = [(i["source_url"], i["page"]) for i in m["items"] if i["source"] == "real"]
        out += [(p["source_url"], p["page"]) for d in m["pdf_e2e_items"] for p in d["pages"] if p["source"] == "real"]
        return out

    def truths(m, base):
        out = {}
        for i in m["items"] + m["out_of_scope_items"]:
            out[i["id"]] = (base / i["truth_file"]).read_text(encoding="utf-8")
        for d in m["pdf_e2e_items"]:
            for p in d["pages"]:
                out[f"{d['id']}-p{p['page']}"] = (base / p["truth_file"]).read_text(encoding="utf-8")
        return {k: sha(S.M.normalise_text(t).encode()) for k, t in out.items() if t.strip()}

    p1, p2 = pairs(v1), pairs(man)
    t1, t2 = truths(v1, V1), truths(man, HERE)
    v1_t = set(t1.values())
    ids = [i["id"] for i in man["items"] + man["out_of_scope_items"] + man["pdf_e2e_items"]]
    return {"real_pairs_v2": len(p2), "real_pairs_shared_with_v1": len(set(p1) & set(p2)),
            "truth_texts_checked_v2": len(t2), "truth_texts_shared_with_v1": sum(1 for h in t2.values() if h in v1_t),
            "ids_unique_across_splits": len(ids) == len(set(ids)), "n_ids": len(ids)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", default="run_v2")
    ap.add_argument("--timeout", type=float, default=30.0)
    ap.add_argument("--limit", type=int, default=0, help="debug: first N items per split (partial runs are not reportable)")
    ap.add_argument("--skip-pdf", action="store_true")
    ap.add_argument("--allow-network", action="store_true")
    ap.add_argument("--allow-uncommitted", action="store_true")
    ap.add_argument("--check-only", action="store_true", help="verify manifest/data hashes + v1 overlap and exit; never calls the engine")
    ap.add_argument("--expect-manifest-sha", default=None)
    ap.add_argument("--resume", action="store_true")
    args = ap.parse_args()

    S = load_v1_scorer()
    msha = metrics_identical(S)
    S.HERE = HERE
    S.RESULTS = HERE / "results"
    S.git_state = lambda: v2_git_state(S)
    print(f"v1 scorer sha256 {sha((V1 / 'score.py').read_bytes())[:16]}; metric module sha256 {msha[:16]} (v2 copy byte-identical); bench dir {HERE.name}")
    if args.check_only:
        man, man_sha = S.verify_manifest()  # re-hashes every v2 data/truth file against the v2 MANIFEST
        ov = overlap_report(S, man)
        print("overlap vs v1:", json.dumps(ov))
        if ov["real_pairs_shared_with_v1"] or ov["truth_texts_shared_with_v1"] or not ov["ids_unique_across_splits"]:
            raise SystemExit("OVERLAP CHECK FAILED")
    S.run(args)


if __name__ == "__main__":
    main()
