"""Score the REAL Tariff Trail OCR engine against the frozen bench (locked metric: briefs/ocr-10-plan.md).

    .venv/Scripts/python eval/ocr_bench/score.py --label <name>

Refuses to run if MANIFEST.json / data / truth hashes do not match, or if the manifest is not committed
(freeze before scoring; override only with --allow-uncommitted for dry checks). Calls the engine only through the
locked interface (engine.ingest.ocr.ocr_image / status, and engine.ingest.document.ingest for the PDF split).
No mock engine exists in this file. Network is blocked in-process by default to prove the engine is local.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import socket
import subprocess
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

import ocrbench_metrics as M

RESULTS = HERE / "results"
PUNCT_FOLD = str.maketrans({"‘": "'", "’": "'", "‚": "'", "‛": "'", "′": "'", "“": '"', "”": '"',
                            "–": "-", "—": "-", "−": "-", "‐": "-", "‑": "-"})


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def fold(s: str) -> str:
    return (s or "").translate(PUNCT_FOLD)


# ----------------------------------------------------------------- integrity
def verify_manifest() -> tuple[dict, str]:
    raw = (HERE / "MANIFEST.json").read_bytes()
    man = json.loads(raw.decode("utf-8"))
    bad = []

    def chk(rel, want):
        p = HERE / rel
        if not p.exists() or sha(p.read_bytes()) != want:
            bad.append(rel)

    for it in man["items"] + man["out_of_scope_items"]:
        chk(it["file"], it["image_sha256"]); chk(it["truth_file"], it["truth_sha256"])
    for d in man["pdf_e2e_items"]:
        chk(d["file"], d["pdf_sha256"])
        for p in d["pages"]:
            chk(p["truth_file"], p["truth_sha256"])
    if bad:
        raise SystemExit(f"REFUSING TO SCORE: {len(bad)} bench files differ from MANIFEST.json (first: {bad[:5]}). Rebuild with build.py or restore.")
    return man, sha(raw)


def git_state() -> dict:
    def g(*a):
        return subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True)
    rel = "eval/ocr_bench/MANIFEST.json"
    tracked = g("ls-files", "--error-unmatch", rel).returncode == 0
    dirty = g("status", "--porcelain", "--", rel, "eval/ocr_bench/truth").stdout.strip()
    head = g("rev-parse", "HEAD").stdout.strip()
    return {"head": head, "manifest_tracked": tracked, "manifest_or_truth_uncommitted_changes": bool(dirty)}


def block_network():
    def deny(*a, **k):
        raise OSError("network blocked by ocr_bench/score.py (engine must be local)")
    socket.socket.connect = deny
    socket.socket.connect_ex = deny
    socket.create_connection = deny
    socket.getaddrinfo = deny


def load_engine():
    sys.path.insert(0, str(ROOT))
    os.environ["TT_OCR_ENGINE"] = "local"
    p = ROOT / "engine" / "ingest" / "ocr.py"
    if not p.exists():
        raise SystemExit("engine/ingest/ocr.py does not exist yet: nothing to score (no mock is used).")
    from engine.ingest import ocr  # noqa: E402
    if Path(ocr.__file__).resolve() != p.resolve():
        raise SystemExit(f"engine.ingest.ocr resolved to {ocr.__file__}, expected {p}")
    return ocr


# ----------------------------------------------------------------- checkpoint (run plumbing only; never changes scoring)
class Checkpoint:
    """Append-only per-call cache so a long run can be resumed after a host/tool time limit.
    Keyed by manifest sha256 + engine file sha256 + timeout; a mismatch refuses to resume."""

    def __init__(self, label: str, key: dict, resume: bool):
        RESULTS.mkdir(exist_ok=True)
        self.path = RESULTS / f"{label}.ckpt.tmp"
        self.done: dict[str, dict] = {}
        if self.path.exists():
            if not resume:
                raise SystemExit(f"checkpoint {self.path.name} exists: pass --resume to continue it, or delete it to start over")
            lines = self.path.read_text(encoding="utf-8").splitlines()
            head = json.loads(lines[0]) if lines else {}
            if head.get("key") != key:
                raise SystemExit(f"REFUSING TO RESUME: checkpoint key {head.get('key')} != current {key}")
            for ln in lines[1:]:
                try:
                    rec = json.loads(ln)
                except json.JSONDecodeError:
                    break  # torn last line from a killed run: recompute from here
                self.done[rec["id"]] = rec["call"]
            self.f = self.path.open("a", encoding="utf-8")
        else:
            self.f = self.path.open("w", encoding="utf-8")
            self.f.write(json.dumps({"key": key}) + "\n"); self.f.flush()

    def get(self, cid, fn):
        if cid in self.done:
            return self.done[cid]
        call = fn()
        self.f.write(json.dumps({"id": cid, "call": call}, ensure_ascii=False, default=str) + "\n"); self.f.flush()
        self.done[cid] = call
        return call


# ----------------------------------------------------------------- calls
def call_ocr(ocr, data: bytes, timeout_s: float) -> dict:
    t0 = time.perf_counter()
    try:
        r = ocr.ocr_image(data, language="en-US", timeout_s=timeout_s)
    except Exception as e:  # OcrUnavailable or anything else: engine error, counts as failure
        return {"status": "error", "text": None, "wall_s": time.perf_counter() - t0,
                "error": f"{type(e).__name__}:{getattr(e, 'reason', '')}:{str(e)[:160]}"}
    wall = time.perf_counter() - t0
    st = getattr(r, "status", None)
    st = st if st in ("ok", "unreadable") else "error"
    return {"status": st, "text": r.text if st != "error" else None, "wall_s": wall, "engine_seconds": getattr(r, "seconds", None),
            "rotation": getattr(r, "rotation", None), "engine": getattr(r, "engine", None), "language": getattr(r, "language", None),
            "local": getattr(r, "local", None), "engine_version": getattr(r, "engine_version", None),
            "notes": list(getattr(r, "notes", ()) or ()), "error": None if st != "error" else f"bad status {getattr(r, 'status', None)!r}"}


def score_item(item: dict, call: dict, truth: str) -> dict:
    j = M.judge(truth, call["text"], call["status"])
    jf = M.judge(fold(truth), fold(call["text"]) if call["text"] is not None else None, call["status"])
    c = M.cer(truth, call["text"]) if call["status"] == "ok" else None
    return {
        "id": item["id"], "passed": j["passed"], "f1": round(j["f1"], 4), "f1_ok": j["f1_ok"], "critical_ok": j["critical_ok"],
        "not_rejected": j["not_rejected"], "n_critical": j["n_critical"], "critical_found": j["critical_found"],
        "critical_missing": j["critical_missing"][:20], "n_critical_missing": len(j["critical_missing"]),
        "passed_folded_quotes_dashes": jf["passed"], "cer": None if c is None else round(c, 4),
        "status": call["status"], "error": call.get("error"), "wall_s": round(call["wall_s"], 3), "engine_seconds": call.get("engine_seconds"),
        "rotation_applied": call.get("rotation"), "n_out_tokens": len(M.tokens(call["text"] or "")),
    }


def pct(k, n):
    lo, hi = M.wilson(k, n)
    return {"n": n, "passes": k, "rate": round(k / n, 4) if n else None, "wilson95": [round(lo, 4), round(hi, 4)]}


def breakdown(rows, items_by_id, keyfn):
    groups = defaultdict(list)
    for r in rows:
        for k in keyfn(items_by_id[r["id"]]):
            groups[k].append(r["passed"])
    return {k: pct(sum(v), len(v)) for k, v in sorted(groups.items())}


def run(args):
    man, man_sha = verify_manifest()
    git = git_state()
    if not args.allow_uncommitted and (not git["manifest_tracked"] or git["manifest_or_truth_uncommitted_changes"]):
        raise SystemExit("REFUSING TO SCORE: MANIFEST.json/truth are not committed (freeze first), or have uncommitted changes. Use --allow-uncommitted only for a dry check.")
    if args.expect_manifest_sha and args.expect_manifest_sha != man_sha:
        raise SystemExit(f"REFUSING TO SCORE: manifest sha256 {man_sha} != expected {args.expect_manifest_sha}")
    if args.check_only:
        print(f"manifest OK sha256={man_sha} in_scope={len(man['items'])} oos={len(man['out_of_scope_items'])} pdf_pages={man['totals']['pdf_e2e_pages']}")
        return
    ocr = load_engine()
    if not args.allow_network:
        block_network()
    st = ocr.status()
    print("engine status:", json.dumps(st, default=str))

    eng_sha = {f: sha((ROOT / "engine" / "ingest" / f).read_bytes()) for f in ("ocr.py", "pdf.py", "photo.py", "document.py")}
    ck = Checkpoint(args.label, {"manifest": man_sha, "engine_files": eng_sha, "timeout": args.timeout,
                                 "limit": args.limit, "network_blocked": not args.allow_network}, args.resume)
    print(f"checkpoint {ck.path.name}: {len(ck.done)} calls reused", flush=True)
    items = man["items"][: args.limit] if args.limit else man["items"]
    by_id = {i["id"]: i for i in items}
    rows, outputs, calls = [], {}, []
    for k, it in enumerate(items, 1):
        data = (HERE / it["file"]).read_bytes()
        truth = (HERE / it["truth_file"]).read_text(encoding="utf-8")
        call = ck.get(it["id"], lambda: call_ocr(ocr, data, args.timeout))
        calls.append(call)
        rows.append(score_item(it, call, truth))
        outputs[it["id"]] = call["text"]
        print(f"  in_scope {k}/{len(items)} {it['id']} {call['status']} {call['wall_s']:.1f}s pass so far {sum(r['passed'] for r in rows)}", flush=True)

    # ---- out of scope
    oos_rows, oos_items = [], man["out_of_scope_items"][: args.limit] if args.limit else man["out_of_scope_items"]
    for it in oos_items:
        data = (HERE / it["file"]).read_bytes()
        truth = (HERE / it["truth_file"]).read_text(encoding="utf-8")
        call = ck.get(it["id"], lambda: call_ocr(ocr, data, args.timeout))
        print(f"  oos {it['id']} {call['status']} {call['wall_s']:.1f}s", flush=True)
        calls.append(call)
        cl = M.classify_out_of_scope(truth, call["text"], call["status"])
        oos_rows.append({"id": it["id"], "category": it["category"], **cl, "status": call["status"], "error": call.get("error"),
                         "n_out_tokens": len(M.tokens(call["text"] or "")), "wall_s": round(call["wall_s"], 3)})
        outputs[it["id"]] = call["text"]

    # ---- pdf e2e (through the real ingest path)
    e2e_rows, doc_rows = [], []
    if not args.skip_pdf:
        from engine.ingest import IngestError
        from engine.ingest.document import ingest
        for d in man["pdf_e2e_items"]:
            data = (HERE / d["file"]).read_bytes()

            def run_doc(data=data, d=d):
                t0 = time.perf_counter()
                doc, err = None, None
                try:
                    doc = ingest(data, filename=d["filename"])
                except IngestError as e:
                    err = f"IngestError:{getattr(e, 'status', '')}:{str(e)[:160]}"
                except Exception as e:
                    err = f"{type(e).__name__}:{str(e)[:160]}"
                wall = time.perf_counter() - t0
                page_text: dict[int, str] = defaultdict(str)
                non_local = 0
                if doc is not None:
                    for s in doc.segments:
                        kind = getattr(s.kind, "value", s.kind)
                        if kind == "ocr" and s.page:
                            page_text[s.page] += doc.text[s.start:s.end] + "\n"
                            if getattr(s, "derived_by", None) not in (None, "local_ocr"):
                                non_local += 1
                return {"err": err, "wall": wall, "page_text": {str(k): v for k, v in page_text.items()}, "non_local": non_local,
                        "limitations": [str(x) for x in list(getattr(doc, "limitations", []) or [])[:5]] if doc is not None else None,
                        "derivation_method": str(getattr(getattr(doc, "derivation", None), "method", None)) if doc is not None else None}

            res = ck.get(d["id"], run_doc)
            err, wall, non_local = res["err"], res["wall"], res["non_local"]
            page_text = {int(k): v for k, v in res["page_text"].items()}
            print(f"  pdf {d['id']} err={err} {wall:.1f}s pages_with_ocr={sorted(page_text)}", flush=True)
            calls.append({"status": "error" if err else "ok", "wall_s": wall})
            doc_rows.append({"id": d["id"], "source": d["source"], "error": err, "wall_s": round(wall, 2), "n_pages": d["n_pages"],
                             "ocr_pages_found": sorted(page_text), "non_local_segments": non_local,
                             "limitations": res["limitations"], "derivation_method": res["derivation_method"]})
            for pos, p in enumerate(d["pages"], 1):  # position in the e2e PDF; p["page"] is the SOURCE page (None for synthetic)
                truth = (HERE / p["truth_file"]).read_text(encoding="utf-8")
                if err:
                    call = {"status": "error", "text": None, "wall_s": wall / d["n_pages"], "error": err}
                elif pos in page_text and page_text[pos].strip():
                    call = {"status": "ok", "text": page_text[pos], "wall_s": wall / d["n_pages"]}
                else:
                    call = {"status": "unreadable", "text": None, "wall_s": wall / d["n_pages"], "error": "no OCR segment text for page"}
                r = score_item({"id": f"{d['id']}-p{pos}"}, call, truth)
                r["source"] = p["source"]
                e2e_rows.append(r)
                outputs[r["id"]] = call["text"]

    # ---- aggregate
    n = len(rows)
    k = sum(r["passed"] for r in rows)
    ok_rows = [r for r in rows if r["status"] == "ok"]
    crit_total = sum(r["n_critical"] for r in rows)
    crit_found = sum(r["critical_found"] for r in rows)
    lat = [r["wall_s"] for r in rows]
    n_calls = len(calls)
    n_err = sum(1 for c in calls if c["status"] == "error")
    cers = [r["cer"] for r in ok_rows if r["cer"] is not None]
    ob = defaultdict(Counter)
    for r in oos_rows:
        ob[r["category"]][r["behaviour"]] += 1
    summary = {
        "label": args.label, "manifest_sha256": man_sha, "git": git, "network_blocked": not args.allow_network,
        "engine_status": st, "engine_identity": Counter((c.get("engine"), c.get("engine_version"), c.get("language"), c.get("local")) for c in calls if c.get("engine")).most_common(3),
        "main_metric": {**pct(k, n), "target": 0.95, "point_estimate_meets_95": (k / n >= 0.95) if n else None,
                        "wilson_lower_meets_95": (M.wilson(k, n)[0] >= 0.95) if n else None,
                        "component_pass_rates": {"f1_ge_0.95": pct(sum(r["f1_ok"] for r in rows), n), "critical_tokens_exact": pct(sum(r["critical_ok"] for r in rows), n),
                                                "not_rejected": pct(sum(r["not_rejected"] for r in rows), n)},
                        "sensitivity_folded_quotes_dashes_pass": pct(sum(r["passed_folded_quotes_dashes"] for r in rows), n)},
        "secondary": {"cer_mean": round(sum(cers) / len(cers), 4) if cers else None, "cer_median": round(M.percentile(cers, 0.5), 4) if cers else None,
                      "critical_token_recall_overall": round(crit_found / crit_total, 4) if crit_total else None,
                      "unreadable_in_scope": sum(r["status"] == "unreadable" for r in rows), "engine_errors_in_scope": sum(r["status"] == "error" for r in rows)},
        "availability": {"calls": n_calls, "engine_errors": n_err, "rate": round(1 - n_err / n_calls, 4) if n_calls else None},
        "latency_s_in_scope": {"p50": round(M.percentile(lat, 0.5), 3) if lat else None, "p95": round(M.percentile(lat, 0.95), 3) if lat else None, "max": round(max(lat), 3) if lat else None},
        "breakdown": {
            "source": breakdown(rows, by_id, lambda i: [i["source"]]),
            "family": breakdown(rows, by_id, lambda i: [i["family"]]),
            "kind": breakdown(rows, by_id, lambda i: [i["kind"]]),
            "profile": breakdown(rows, by_id, lambda i: [i["degradation"]["profile"]]),
            "degradation_flag": breakdown(rows, by_id, lambda i: i["degradation"]["flags"]),
            "source_x_rotation": breakdown(rows, by_id, lambda i: [f"{i['source']}:{'rot' if i['degradation']['rot'] else 'upright'}"]),
        },
        "out_of_scope": {"n": len(oos_rows), "acceptable": sum(r["acceptable"] for r in oos_rows),
                         "acceptable_rate": round(sum(r["acceptable"] for r in oos_rows) / len(oos_rows), 4) if oos_rows else None,
                         "behaviour_by_category": {c: dict(v) for c, v in ob.items()},
                         "invented_critical_examples": [{"id": r["id"], "invented": r["invented"][:8]} for r in oos_rows if r["behaviour"] == "invented"],
                         "note": "reported separately; never mixed into the main denominator"},
        "pdf_e2e": {"pages": pct(sum(r["passed"] for r in e2e_rows), len(e2e_rows)) if e2e_rows else None,
                    "by_source": {s: pct(sum(r["passed"] for r in e2e_rows if r["source"] == s), sum(1 for r in e2e_rows if r["source"] == s)) for s in ("real", "synthetic") if any(r["source"] == s for r in e2e_rows)},
                    "documents": doc_rows},
    }
    RESULTS.mkdir(exist_ok=True)
    out = {"summary": summary, "in_scope_items": rows, "out_of_scope_items": oos_rows, "pdf_e2e_pages": e2e_rows}
    (RESULTS / f"{args.label}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
    (RESULTS / f"{args.label}.outputs.json").write_text(json.dumps(outputs, ensure_ascii=False) + "\n", encoding="utf-8")
    (RESULTS / f"{args.label}.md").write_text(render_md(summary), encoding="utf-8")
    print(render_md(summary))


def render_md(s) -> str:
    m = s["main_metric"]
    L = [f"# OCR bench result: {s['label']}", "",
         f"Manifest sha256 `{s['manifest_sha256']}`; repo HEAD `{s['git']['head'][:10]}`; network blocked in-process: {s['network_blocked']}.", "",
         f"**In-scope pass rate: {m['passes']}/{m['n']} = {m['rate']:.1%}** (Wilson 95%: {m['wilson95'][0]:.1%} to {m['wilson95'][1]:.1%}); "
         f"point estimate >= 95%: {m['point_estimate_meets_95']}; CI lower bound >= 95%: {m['wilson_lower_meets_95']}.",
         "Claim holds only for this measured scope (printed English spec sheets and labels, real documents re-rendered and degraded in software, plus synthetic).", ""]
    cp = m["component_pass_rates"]
    L += [f"Components: F1>=0.95 {cp['f1_ge_0.95']['rate']:.1%}; critical tokens exact {cp['critical_tokens_exact']['rate']:.1%}; not rejected {cp['not_rejected']['rate']:.1%}.",
          f"Sensitivity (secondary, not the claim): quotes/dashes folded {m['sensitivity_folded_quotes_dashes_pass']['rate']:.1%}.", ""]
    sc = s["secondary"]
    L += [f"Secondary: CER mean {sc['cer_mean']}, median {sc['cer_median']}; critical-token recall {sc['critical_token_recall_overall']}; "
          f"unreadable {sc['unreadable_in_scope']}; engine errors {sc['engine_errors_in_scope']}.",
          f"Availability {s['availability']['rate']} ({s['availability']['engine_errors']} errors / {s['availability']['calls']} calls). "
          f"Latency p50 {s['latency_s_in_scope']['p50']}s, p95 {s['latency_s_in_scope']['p95']}s.", "", "## Breakdown", "", "| group | key | n | pass | rate | Wilson 95% |", "|---|---|---|---|---|---|"]
    for g, d in s["breakdown"].items():
        for key, v in d.items():
            L.append(f"| {g} | {key} | {v['n']} | {v['passes']} | {v['rate']:.1%} | {v['wilson95'][0]:.1%} to {v['wilson95'][1]:.1%} |")
    o = s["out_of_scope"]
    L += ["", "## Out of scope (separate)", "", f"Acceptable (rejected or no invented critical tokens): {o['acceptable']}/{o['n']}.", "",
          "| category | behaviours |", "|---|---|"] + [f"| {c} | {v} |" for c, v in o["behaviour_by_category"].items()]
    p = s["pdf_e2e"]
    if p["pages"]:
        L += ["", "## Scanned PDF end-to-end (through ingest, per page)", "", f"Pages passing: {p['pages']['passes']}/{p['pages']['n']} ({p['pages']['rate']:.1%}). "
              f"Non-local OCR segments: {sum(d['non_local_segments'] for d in p['documents'])}."]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=False, default="run")
    ap.add_argument("--timeout", type=float, default=30.0)
    ap.add_argument("--limit", type=int, default=0, help="debug: first N items per split (partial runs are not reportable)")
    ap.add_argument("--skip-pdf", action="store_true")
    ap.add_argument("--allow-network", action="store_true")
    ap.add_argument("--allow-uncommitted", action="store_true")
    ap.add_argument("--check-only", action="store_true", help="verify manifest/data hashes and exit; never calls the engine")
    ap.add_argument("--expect-manifest-sha", default=None)
    ap.add_argument("--resume", action="store_true", help="continue results/<label>.ckpt.tmp from an interrupted run (same manifest, engine file and timeout)")
    run(ap.parse_args())
