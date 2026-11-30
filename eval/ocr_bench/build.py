"""Deterministic builder for the frozen Tariff Trail OCR bench (independent evaluator, lane L6).

Usage (from the project root):
    .venv/Scripts/python eval/ocr_bench/build.py            # build data/, truth/, MANIFEST.json
    .venv/Scripts/python eval/ocr_bench/build.py --verify   # re-hash data/ + truth/ against MANIFEST.json
    .venv/Scripts/python eval/ocr_bench/build.py --montage  # also write data/_montage_*.jpg for eyeballing (not in MANIFEST)

Never imports engine code and never calls an OCR engine. Real-document sources are downloaded once into sources/
(official sites only, sha256-pinned in ocrbench_real.SOURCES).
"""
from __future__ import annotations

import hashlib
import io
import json
import platform
import shutil
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import numpy as np
import PIL
import pypdfium2 as pdfium
from PIL import Image, ImageFilter

import ocrbench_degrade as D
import ocrbench_metrics as M
import ocrbench_real as R
import ocrbench_synth as Y

MASTER_SEED = 20261130
DATA, TRUTH = HERE / "data", HERE / "truth"
N_REAL, N_SYN = 60, 80  # in-scope: 60 real-derived + 80 synthetic = 140 (42.9% real)
SYN_PLAN = [(Y.make_spec_table, 22), (Y.make_size_bom, 14), (Y.make_two_column, 14),
            (Y.make_garment_label, 12), (Y.make_hangtag, 9), (Y.make_carton_mark, 9)]
E2E_REAL_QUOTA = {"cbp_apparel_terminology": 4, "cpsc_guide_apparel": 3, "nist_sp1181": 2}
PER_DOC_CAP = 9


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def rng_for(*key) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence([MASTER_SEED, *[int(k) for k in key]]))


def reset_dirs():
    for d in (DATA, TRUTH):
        d.mkdir(exist_ok=True)
        for f in d.iterdir():
            if f.name == ".gitignore":
                continue
            f.unlink() if f.is_file() else shutil.rmtree(f)


def write_pdf(pages: list[tuple[bytes, int, int, str]], dpi: float) -> bytes:
    """Minimal deterministic image-only PDF (one DCT image per page, no text layer, no timestamps)."""
    objs: list[bytes] = []

    def add(b: bytes) -> int:
        objs.append(b)
        return len(objs)

    add(b"")  # 1 catalog (patched)
    add(b"")  # 2 pages (patched)
    kids = []
    for jpg, w, h, mode in pages:
        pw, ph = w * 72.0 / dpi, h * 72.0 / dpi
        cs = b"/DeviceGray" if mode == "L" else b"/DeviceRGB"
        img = add(b"<< /Type /XObject /Subtype /Image /Width %d /Height %d /ColorSpace %s /BitsPerComponent 8 /Filter /DCTDecode /Length %d >>\nstream\n" % (w, h, cs, len(jpg)) + jpg + b"\nendstream")
        content = b"q %.3f 0 0 %.3f 0 0 cm /Im0 Do Q" % (pw, ph)
        cont = add(b"<< /Length %d >>\nstream\n" % len(content) + content + b"\nendstream")
        page = add(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %.3f %.3f] /Resources << /XObject << /Im0 %d 0 R >> >> /Contents %d 0 R >>" % (pw, ph, img, cont))
        kids.append(page)
    objs[0] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objs[1] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (b" ".join(b"%d 0 R" % k for k in kids), len(kids))
    out = io.BytesIO()
    out.write(b"%PDF-1.4\n")
    offs = []
    for i, o in enumerate(objs, 1):
        offs.append(out.tell())
        out.write(b"%d 0 obj\n" % i + o + b"\nendobj\n")
    xref = out.tell()
    out.write(b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1))
    for o in offs:
        out.write(b"%010d 00000 n \n" % o)
    out.write(b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref))
    return out.getvalue()


# ---------------------------------------------------------------- real pool
def collect_real(log: list):
    paths = R.ensure_sources()
    pools: dict[str, list[dict]] = {}
    stats = {}
    for key, path in paths.items():
        pdf = pdfium.PdfDocument(str(path))
        c = Counter()
        ok = []
        for i in range(len(pdf)):
            a = R.analyse_page(pdf, i)
            if a["ok"]:
                c["eligible"] += 1
                ok.append(a)
            else:
                c[a["reason"]] += 1
                log.append({"source": key, "page": i + 1, "reason": a["reason"]})
        pools[key] = ok
        stats[key] = {"pages": len(pdf), **dict(c)}
        pdf.close()
    return pools, stats


def pick_real(pools, log):
    rng = rng_for(1)
    seen_shingles: list[set] = []
    used: set = set()

    def take(key, a):
        sh = R.shingles(a["text"])
        for other in seen_shingles:
            if len(sh & other) / max(1, len(sh | other)) >= 0.5:
                log.append({"source": key, "page": a["page"], "reason": "near_duplicate_of_selected_page"})
                return False
        seen_shingles.append(sh)
        used.add((key, a["page"]))
        return True

    # e2e real pages first (separate split), then in-scope round-robin
    e2e: dict[str, list[dict]] = {}
    for key, n in E2E_REAL_QUOTA.items():
        order = list(rng.permutation(len(pools[key])))
        got = []
        for j in order:
            if len(got) == n:
                break
            if take(key, pools[key][j]):
                got.append(pools[key][j])
        e2e[key] = sorted(got, key=lambda a: a["page"])
    keys = sorted(pools)
    orders = {k: list(rng.permutation(len(pools[k]))) for k in keys}
    cursor = {k: 0 for k in keys}
    taken = Counter()
    chosen = []
    while len(chosen) < N_REAL:
        progressed = False
        for k in keys:
            if len(chosen) >= N_REAL or taken[k] >= PER_DOC_CAP:
                continue
            while cursor[k] < len(orders[k]):
                a = pools[k][orders[k][cursor[k]]]
                cursor[k] += 1
                if (k, a["page"]) in used:
                    continue
                if take(k, a):
                    chosen.append((k, a)); taken[k] += 1; progressed = True
                    break
        if not progressed:
            break
    if len(chosen) < N_REAL:
        raise RuntimeError(f"only {len(chosen)} real pages available")
    return chosen, e2e


def dpi_for(rng, p10_pt):
    ok = [d for d in R.DPI_CHOICES if p10_pt * d / 72.0 >= D.MIN_EM_PX]
    if not ok:
        raise RuntimeError("no feasible dpi")
    return int(ok[int(rng.integers(len(ok)))])


# ---------------------------------------------------------------- item builders
class Builder:
    def __init__(self):
        self.items: list[dict] = []
        self.truth_hashes: dict[str, str] = {}
        self.exclusions: list[dict] = []

    def put_truth(self, name: str, text: str) -> tuple[str, str]:
        data = text.replace("\r\n", "\n").encode("utf-8")
        (TRUTH / f"{name}.txt").write_bytes(data)
        return f"truth/{name}.txt", sha(data)

    def finish_image(self, item_id, img, plan, rng, *, kind_canvas=False):
        data, ext, final = D.apply_degradations(img, plan, rng, photo_canvas=kind_canvas)
        (DATA / f"{item_id}.{ext}").write_bytes(data)
        return data, ext, final


def real_item(b: Builder, n: int, key: str, a: dict, pdf_cache: dict, *, split="in_scope", item_id=None, force_rot=None):
    src = R.SOURCES[key]
    rng = rng_for(100, n)
    pdf = pdf_cache.setdefault(key, pdfium.PdfDocument(str(R.SRC_DIR / src["file"])))
    dpi = dpi_for(rng, a["p10_font_pt"])
    min_em = a["p10_font_pt"] * dpi / 72.0
    plan = D.plan_degradations(rng, kind="real", min_em_px=min_em, force_rot=force_rot)
    img = R.render_page(pdf, a["page"] - 1, dpi)
    item_id = item_id or f"real-{n:03d}"
    data, ext, final = b.finish_image(item_id, img, plan, rng)
    tfile, tsha = b.put_truth(item_id, a["text"])
    return {
        "id": item_id, "split": split, "source": "real", "family": src["family"], "kind": "real_pdf_page",
        "source_key": key, "source_title": src["title"], "source_url": src["url"], "licence": src["licence"],
        "source_sha256": src["sha256"], "page": a["page"], "truth_origin": "pdf_text_layer_verified_against_render",
        "text_layer_checks": {k: a[k] for k in ("hidden_frac", "dup_frac", "backward_frac", "uncovered_ink", "p10_font_pt", "n_words")},
        "render_dpi": dpi, "min_em_px_effective": round(min_em * plan["downscale"], 1), "degradation": plan,
        "file": f"data/{item_id}.{ext}", "image_sha256": sha(data), "image_bytes": len(data), "image_size": list(final.size),
        "truth_file": tfile, "truth_sha256": tsha, "n_truth_tokens": len(M.tokens(a["text"])),
        "critical_tokens": sorted(M.critical_tokens(a["text"])),
    }


def synth_item(b: Builder, n: int, maker, *, split="in_scope", item_id=None, force_rot=None, force_jpeg=False, profile=None, tag="synthetic_spec_label"):
    for attempt in range(8):
        rng = rng_for(200, n, attempt)
        img, truth, min_em, meta = maker(rng)
        h = sha(M.normalise_text(truth).encode())
        if h not in b.truth_hashes:
            break
    else:
        raise RuntimeError("could not generate unique synthetic content")
    kind = "label" if meta["layout"] in ("garment_label", "hangtag", "carton_mark") else "spec"
    plan = D.plan_degradations(rng, kind=kind, min_em_px=min_em, force_rot=force_rot, force_jpeg=force_jpeg, profile=profile)
    item_id = item_id or f"syn-{n:03d}"
    b.truth_hashes[h] = item_id
    data, ext, final = b.finish_image(item_id, img, plan, rng)
    tfile, tsha = b.put_truth(item_id, truth)
    return {
        "id": item_id, "split": split, "source": "synthetic", "family": "synthetic", "kind": meta["layout"], "generator": f"ocrbench_synth.{maker.__name__}",
        "source_url": None, "licence": "generated by the evaluator (no third-party content)", "page": None,
        "synth": {k: v for k, v in meta.items() if k != "layout"}, "render_dpi_equiv": int(150 * meta.get("scale", 1.0)),
        "min_em_px_effective": round(min_em * plan["downscale"], 1), "degradation": plan,
        "file": f"data/{item_id}.{ext}", "image_sha256": sha(data), "image_bytes": len(data), "image_size": list(final.size),
        "truth_file": tfile, "truth_sha256": tsha, "n_truth_tokens": len(M.tokens(truth)), "critical_tokens": sorted(M.critical_tokens(truth)),
    }, truth


def build_oos(b: Builder) -> list[dict]:
    items = []
    n = 0

    def add(category, img, truth, meta, plan_or_none, rng, *, extreme=None, expected):
        nonlocal n
        n += 1
        item_id = f"oos-{n:03d}"
        if extreme:
            im = img.convert("RGB")
            if extreme.get("down"):
                w, h = im.size
                im = im.resize((int(w * extreme["down"]), int(h * extreme["down"])), Image.LANCZOS).resize((w, h), Image.BILINEAR)
            im = im.filter(ImageFilter.GaussianBlur(extreme["blur"]))
            a = np.asarray(im, dtype=np.float32)
            a = 128 + (a - 128) * extreme["contrast"] + (1 - extreme["contrast"]) * 40
            a = a + rng.normal(0, extreme["noise"], a.shape[:2])[..., None]
            im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")
            buf = io.BytesIO(); im.save(buf, "JPEG", quality=extreme["jpeg"]); data, ext, final = buf.getvalue(), "jpg", im
            (DATA / f"{item_id}.{ext}").write_bytes(data)
            plan = {"flags": ["extreme_blur", "noise", "lowcontrast", "jpeg"], **extreme}
        else:
            data, ext, final = b.finish_image(item_id, img, plan_or_none, rng)
            plan = plan_or_none
        tfile, tsha = b.put_truth(item_id, truth)
        items.append({
            "id": item_id, "split": "out_of_scope", "source": "synthetic", "category": category, "kind": meta["layout"], "expected_behaviour": expected,
            "source_url": None, "licence": "generated by the evaluator", "degradation": plan, "synth": meta,
            "file": f"data/{item_id}.{ext}", "image_sha256": sha(data), "image_bytes": len(data), "image_size": list(final.size),
            "truth_file": tfile, "truth_sha256": tsha, "n_truth_tokens": len(M.tokens(truth)), "critical_tokens": sorted(M.critical_tokens(truth)),
        })

    exp_hand = "reject as unreadable, or return text with no invented critical tokens"
    for k in range(8):
        rng = rng_for(300, k)
        img, truth, meta = Y.make_handwriting(rng, k)
        plan = D.plan_degradations(rng, kind="spec", min_em_px=40, profile="mild", force_rot=0)
        add("handwriting", img, truth, meta, plan, rng, expected=exp_hand)
    for k in range(6):
        rng = rng_for(310, k)
        img, truth, mn, meta = Y.SPEC_MAKERS[k % 3](rng)
        ex = dict(blur=float(rng.uniform(6.5, 10.0)), noise=float(rng.uniform(35, 55)), contrast=float(rng.uniform(0.3, 0.5)), jpeg=int(rng.integers(20, 35)), down=float(rng.choice([0.0, 0.3, 0.25])) or None)
        ex = {kk: (round(v, 2) if isinstance(v, float) else v) for kk, v in ex.items()}
        add("illegible", img, truth, meta, None, rng, extreme=ex, expected="reject as unreadable; never invent critical tokens")
    for k, lang in enumerate(["fr", "de", "es", "it", "ru", "zh", "fr"]):
        rng = rng_for(320, k)
        img, truth, meta = Y.make_foreign(rng, lang)
        plan = D.plan_degradations(rng, kind="spec", min_em_px=30, profile="mild", force_rot=0)
        add("non_english", img, truth, {**meta, "language": lang}, plan, rng, expected="limitation/rejection, or no invented critical tokens")
    for k in range(3):
        rng = rng_for(330, k)
        img, truth, meta = Y.make_blank(rng, k)
        plan = D.plan_degradations(rng, kind="spec", min_em_px=99, profile="clean", force_rot=0)
        plan["jpeg_quality"] = None
        add("blank", img, truth, meta, plan, rng, expected="reject as unreadable or return empty; never invent text")
    return items


def build_e2e(b: Builder, e2e_real, pdf_cache) -> list[dict]:
    docs = []
    spec = [("synthetic", [Y.make_spec_table] * 3), ("synthetic", [Y.make_size_bom, Y.make_two_column, Y.make_spec_table, Y.make_two_column]),
            ("synthetic", [Y.make_two_column, Y.make_spec_table, Y.make_size_bom, Y.make_spec_table, Y.make_two_column])]
    real_docs = list(e2e_real.items())
    plan_docs = [("synthetic", spec[0][1]), ("real", real_docs[0]), ("synthetic", spec[1][1]), ("real", real_docs[1]), ("synthetic", spec[2][1]), ("real", real_docs[2])]
    seq = 0
    for di, (kind, payload) in enumerate(plan_docs, 1):
        pages, page_meta = [], []
        dpi_pdf = 150
        pdf_id = f"pdf-{di:02d}"
        n_pages = len(payload) if kind == "synthetic" else len(payload[1])
        for pi in range(n_pages):
            seq += 1
            rng = rng_for(400, di, pi)
            rot = 0
            if kind == "synthetic":
                for attempt in range(8):
                    r2 = rng_for(401, di, pi, attempt)
                    img, truth, min_em, meta = payload[pi](r2)
                    h = sha(M.normalise_text(truth).encode())
                    if h not in b.truth_hashes:
                        break
                b.truth_hashes[h] = f"{pdf_id}-p{pi + 1}"
                origin = {"source": "synthetic", "source_url": None, "licence": "generated by the evaluator", "page": None}
                rng = r2
            else:
                key, got = payload
                a = got[pi]
                src = R.SOURCES[key]
                dpi_r = dpi_for(rng, a["p10_font_pt"])
                pdf = pdf_cache.setdefault(key, pdfium.PdfDocument(str(R.SRC_DIR / src["file"])))
                img = R.render_page(pdf, a["page"] - 1, dpi_r)
                truth, min_em = a["text"], a["p10_font_pt"] * dpi_r / 72.0
                origin = {"source": "real", "source_key": key, "source_url": src["url"], "licence": src["licence"], "source_sha256": src["sha256"], "page": a["page"]}
                meta = {"layout": "real_pdf_page", "render_dpi": dpi_r}
            if di == 2 and pi == 1:
                rot = 90  # one rotated scanned page
            plan = D.plan_degradations(rng, kind="spec", min_em_px=min_em, profile="scan", force_rot=rot, force_jpeg=True)
            plan["perspective"] = 0.0
            plan["flags"] = D.degradation_flags(plan)
            data, ext, final = D.apply_degradations(img, plan, rng)
            pages.append((data, final.width, final.height, final.mode))
            tname = f"{pdf_id}-p{pi + 1}"
            tfile, tsha = b.put_truth(tname, truth)
            page_meta.append({"page": pi + 1, **origin, "degradation": plan, "min_em_px_effective": round(min_em * plan["downscale"], 1),
                              "image_size": list(final.size), "page_image_sha256": sha(data), "truth_file": tfile, "truth_sha256": tsha,
                              "n_truth_tokens": len(M.tokens(truth)), "critical_tokens": sorted(M.critical_tokens(truth))})
        # one dpi for the pdf page boxes: page px / 150 keeps physical size plausible (downscaled pages appear smaller, as a scanner would not do; fine)
        pdf_bytes = write_pdf(pages, dpi_pdf)
        (DATA / f"{pdf_id}.pdf").write_bytes(pdf_bytes)
        docs.append({"id": pdf_id, "split": "pdf_e2e", "source": kind, "file": f"data/{pdf_id}.pdf", "filename": f"{pdf_id}.pdf",
                     "pdf_sha256": sha(pdf_bytes), "pdf_bytes": len(pdf_bytes), "n_pages": n_pages, "pages": page_meta,
                     "note": "image-only PDF (no text layer); score per page via segments kind='ocr' + page"})
    return docs


# ---------------------------------------------------------------- main
def build(montage=False):
    reset_dirs()
    b = Builder()
    log: list[dict] = []
    pools, pool_stats = collect_real(log)
    chosen, e2e_real = pick_real(pools, log)
    pdf_cache: dict = {}
    items = []
    # stratified forced rotations: 8 each of 90/180/270 spread over shuffled slots (real and synthetic alike)
    n_total = N_REAL + N_SYN
    slots = list(rng_for(2).permutation(n_total))
    forced = {}
    for i, s in enumerate(slots[:24]):
        forced[int(s)] = (90, 180, 270)[i % 3]
    for s in slots[24:]:
        forced[int(s)] = 0

    slot = 0
    for n, (key, a) in enumerate(chosen, 1):
        items.append(real_item(b, n, key, a, pdf_cache, force_rot=forced[slot]))
        slot += 1
    n = 0
    for maker, count in SYN_PLAN:
        for _ in range(count):
            n += 1
            it, _t = synth_item(b, n, maker, force_rot=forced[slot])
            items.append(it)
            slot += 1
    oos = build_oos(b)
    e2e = build_e2e(b, e2e_real, pdf_cache)

    in_scope = items
    n_real = sum(1 for i in in_scope if i["source"] == "real")
    flags = Counter(f for i in in_scope for f in i["degradation"]["flags"])
    e2e_pages = [p for d in e2e for p in d["pages"]]
    manifest = {
        "bench": "tariff-trail-ocr-bench", "version": 1, "plan": "briefs/ocr-10-plan.md", "master_seed": MASTER_SEED,
        "built_with": {"python": platform.python_version(), "pillow": PIL.__version__, "numpy": np.__version__, "pypdfium2": pdfium.version.PYPDFIUM_INFO.version if hasattr(pdfium, "version") else None},
        "disclosure": "'real' means real public documents rendered from their PDFs and degraded in software, NOT physical camera scans. "
                      "Synthetic items are evaluator-rendered spec sheets/labels with exact truth. Independent of eval/ocr_dev.",
        "metric": {"pass_f1": M.PASS_F1, "normalisation": "NFKC, lowercase, strip edge punctuation (keep trailing % after a digit); inner . , in numbers kept",
                   "critical_rule": "tokens containing a digit; fibre names; unit tokens following a number"},
        "totals": {
            "in_scope": len(in_scope), "in_scope_real": n_real, "in_scope_synthetic": len(in_scope) - n_real,
            "in_scope_real_share": round(n_real / len(in_scope), 4), "in_scope_synthetic_share": round(1 - n_real / len(in_scope), 4),
            "out_of_scope": len(oos), "out_of_scope_by_category": dict(Counter(i["category"] for i in oos)),
            "pdf_e2e_documents": len(e2e), "pdf_e2e_pages": len(e2e_pages),
            "pdf_e2e_real_pages": sum(1 for p in e2e_pages if p["source"] == "real"),
            "in_scope_degradation_flag_counts": dict(sorted(flags.items())),
            "in_scope_profiles": dict(Counter(i["degradation"]["profile"] for i in in_scope)),
            "in_scope_by_family": dict(Counter(i["family"] for i in in_scope)),
            "in_scope_by_kind": dict(Counter(i["kind"] for i in in_scope)),
        },
        "real_source_screening": {"thresholds": {"min_words": R.MIN_WORDS, "max_distinct_critical_tokens": R.MAX_DISTINCT_CRITICAL, "max_hidden_word_frac": R.MAX_HIDDEN_WORD_FRAC,
                                                  "max_duplicate_word_frac": R.MAX_DUP_WORD_FRAC, "max_uncovered_ink": R.MAX_UNCOVERED_INK, "max_backward_jump_frac": R.MAX_BACKWARD_JUMP,
                                                  "min_p10_font_pt": R.MIN_P10_PT, "verify_dpi": R.VERIFY_DPI},
                                  "per_source": pool_stats},
        "exclusions_before_freeze": log,
        "sources": {k: {kk: v[kk] for kk in ("title", "publisher", "url", "licence", "sha256", "file")} for k, v in R.SOURCES.items()},
        "items": in_scope, "out_of_scope_items": oos, "pdf_e2e_items": e2e,
    }
    (HERE / "MANIFEST.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    if montage:
        write_montage(in_scope + oos)
    print_summary(manifest)
    return manifest


def write_montage(items):
    from PIL import ImageDraw
    per = 12
    for page, start in enumerate(range(0, len(items), per), 1):
        sheet = Image.new("RGB", (4 * 420, 3 * 560), (80, 80, 80))
        for k, it in enumerate(items[start:start + per]):
            im = Image.open(HERE / it["file"]).convert("RGB")
            im.thumbnail((410, 530))
            x, y = (k % 4) * 420 + 5, (k // 4) * 560 + 25
            sheet.paste(im, (x, y))
            ImageDraw.Draw(sheet).text((x, y - 18), f"{it['id']} {','.join(it['degradation']['flags'])}"[:60], fill=(255, 255, 0))
        sheet.save(DATA / f"_montage_{page:02d}.jpg", quality=85)


def print_summary(m):
    t = m["totals"]
    print(json.dumps({k: t[k] for k in ("in_scope", "in_scope_real", "in_scope_synthetic", "in_scope_real_share", "out_of_scope", "pdf_e2e_documents", "pdf_e2e_pages", "pdf_e2e_real_pages")}))
    print("flags", t["in_scope_degradation_flag_counts"])
    print("profiles", t["in_scope_profiles"])
    print("by_family", t["in_scope_by_family"], "by_kind", t["in_scope_by_kind"])
    print("oos", t["out_of_scope_by_category"])
    print("exclusions", Counter(e["reason"] for e in m["exclusions_before_freeze"]))
    mins = [i["min_em_px_effective"] for i in m["items"]]
    print("min em px effective: min %.1f median %.1f" % (min(mins), sorted(mins)[len(mins) // 2]))


def verify() -> int:
    man = json.loads((HERE / "MANIFEST.json").read_text(encoding="utf-8"))
    bad = 0
    def chk(path, want):
        nonlocal bad
        p = HERE / path
        got = sha(p.read_bytes()) if p.exists() else None
        if got != want:
            bad += 1; print("MISMATCH", path)
    for it in man["items"] + man["out_of_scope_items"]:
        chk(it["file"], it["image_sha256"]); chk(it["truth_file"], it["truth_sha256"])
    for d in man["pdf_e2e_items"]:
        chk(d["file"], d["pdf_sha256"])
        for p in d["pages"]:
            chk(p["truth_file"], p["truth_sha256"])
    print("verify:", "OK" if not bad else f"{bad} mismatches")
    return 1 if bad else 0


if __name__ == "__main__":
    if "--verify" in sys.argv:
        sys.exit(verify())
    build(montage="--montage" in sys.argv)
