"""Deterministic builder for the FRESH validation set v2 of the Tariff Trail OCR bench (independent evaluator, lane L6).

Usage (from the project root):
    .venv/Scripts/python eval/ocr_bench_v2/build_v2.py             # build data/, truth/, MANIFEST.json
    .venv/Scripts/python eval/ocr_bench_v2/build_v2.py --verify    # re-hash data/ + truth/ against MANIFEST.json
    .venv/Scripts/python eval/ocr_bench_v2/build_v2.py --overlap   # print the v1-vs-v2 overlap check (reads v1 MANIFEST/truth only)
    .venv/Scripts/python eval/ocr_bench_v2/build_v2.py --montage   # also write data/_montage_*.jpg for eyeballing (not in MANIFEST)

Never imports engine code, never calls an OCR engine, never reads eval/ocr_dev or any scoring results. Reads (only) the v1
MANIFEST.json + truth/ so that no v2 source page and no v2 truth text repeats v1 content. Real-document sources are downloaded
once into sources/ (official government hosts, HTTPS, sha256-pinned in ocrbench_real.SOURCES).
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
V1 = HERE.parent / "ocr_bench"
sys.path.insert(0, str(HERE))

import numpy as np
import PIL
import pypdfium2 as pdfium
from PIL import Image, ImageFilter

import ocrbench_degrade as D
import ocrbench_metrics as M
import ocrbench_real as R
import ocrbench_synth as Y

MASTER_SEED = 20261201  # v1 used 20261130: every random stream differs
DATA, TRUTH = HERE / "data", HERE / "truth"
N_REAL, N_SYN = 75, 75  # in-scope: 75 real-derived + 75 synthetic = 150 (50.0% real)
SYN_PLAN = [(Y.make_spec_table, 11), (Y.make_size_bom, 8), (Y.make_two_column, 8), (Y.make_garment_label, 7), (Y.make_hangtag, 6), (Y.make_carton_mark, 5),
            (Y.make_packing_list, 10), (Y.make_test_report, 8), (Y.make_catalog_3col, 7), (Y.make_shipping_label, 5)]  # last four = NEW families
NEW_FAMILY_MAKERS = {m.__name__ for m in Y.NEW_LAYOUTS}
assert sum(c for _, c in SYN_PLAN) == N_SYN
# in-scope real quota per source (sum 75): 60 from NEW documents (80%), 15 from v1 documents but only pages absent from the v1 manifest
INSCOPE_QUOTA = {
    "cfr21_101": 12, "nist_hb130_2023": 11, "nist_sp811": 8, "cfr16_303": 6, "cfr16_423": 3, "cfr16_300": 3, "cfr16_301": 6,
    "hts_ch51": 2, "hts_ch54": 1, "hts_ch55": 2, "hts_ch56": 1, "hts_ch58": 2, "hts_ch59": 1, "hts_ch60": 1, "hts_ch63": 1,
    "cbp_childrens_apparel": 2, "cbp_coated_apparel": 2, "cbp_textile_rules_origin": 2, "cbp_nafta_textiles": 3,
    "cpsc_guide_apparel": 4, "nist_sp1181": 2,
}
assert sum(INSCOPE_QUOTA.values()) == N_REAL
E2E_REAL_QUOTA = {"cfr21_101": 4, "nist_hb130_2023": 3, "cfr16_303": 3}  # three image-only PDFs of real pages (3 to 4 pages each)
N_ROT_EACH = 10  # forced 90/180/270 rotations per angle across the 150 in-scope slots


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


# ---------------------------------------------------------------- v1 overlap inputs (read-only)
def load_v1() -> dict:
    """Everything v2 must not repeat: v1 real (source_url, page) pairs, v1 truth texts (normalised sha + shingles), v1 image hashes."""
    man = json.loads((V1 / "MANIFEST.json").read_text(encoding="utf-8"))
    pages, truth_sha, real_shingles, img_sha = set(), {}, [], set()

    def add_truth(tag, truth_file):
        t = (V1 / truth_file).read_text(encoding="utf-8")
        if t.strip():
            truth_sha[sha(M.normalise_text(t).encode())] = tag
        return t

    for it in man["items"] + man["out_of_scope_items"]:
        t = add_truth(it["id"], it["truth_file"])
        img_sha.add(it["image_sha256"])
        if it["split"] == "in_scope" and it["source"] == "real":
            pages.add((it["source_url"], it["page"]))
            real_shingles.append((it["id"], R.shingles(t)))
    for d in man["pdf_e2e_items"]:
        img_sha.add(d["pdf_sha256"])
        for p in d["pages"]:
            t = add_truth(f"{d['id']}-p{p['page']}", p["truth_file"])
            img_sha.add(p["page_image_sha256"])
            if p["source"] == "real":
                pages.add((p["source_url"], p["page"]))
                real_shingles.append((d["id"], R.shingles(t)))
    return {"manifest_sha256": sha((V1 / "MANIFEST.json").read_bytes()), "pages": pages, "truth_sha": truth_sha, "real_shingles": real_shingles, "img_sha": img_sha}


# ---------------------------------------------------------------- real pool
def collect_real(log: list, v1: dict):
    paths = R.ensure_sources(set(INSCOPE_QUOTA) | set(E2E_REAL_QUOTA))
    pools: dict[str, list[dict]] = {}
    stats = {}
    for key, path in paths.items():
        pdf = pdfium.PdfDocument(str(path))
        c = Counter()
        ok = []
        for i in range(len(pdf)):
            if (R.SOURCES[key]["url"], i + 1) in v1["pages"]:
                c["used_in_v1_manifest"] += 1
                log.append({"source": key, "page": i + 1, "reason": "used_in_v1_manifest"})
                continue
            a = R.analyse_page(pdf, i)
            if a["ok"]:
                sh = R.shingles(a["text"])
                dup = next((vid for vid, vs in v1["real_shingles"] if len(sh & vs) / max(1, len(sh | vs)) >= 0.5), None)
                if dup:
                    c["near_duplicate_of_v1_page"] += 1
                    log.append({"source": key, "page": a["page"], "reason": "near_duplicate_of_v1_page", "v1_item": dup})
                    continue
                c["eligible"] += 1
                ok.append(a)
            else:
                c[a["reason"]] += 1
                log.append({"source": key, "page": a["page"], "reason": a["reason"]})
        pools[key] = ok
        stats[key] = {"pages": len(pdf), "new_vs_v1": R.SOURCES[key]["new_vs_v1"], **dict(c)}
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

    def draw(key, n):
        order = list(rng.permutation(len(pools[key])))
        got = []
        for j in order:
            if len(got) == n:
                break
            a = pools[key][j]
            if (key, a["page"]) in used:
                continue
            if take(key, a):
                got.append(a)
        if len(got) < n:
            raise RuntimeError(f"source {key}: only {len(got)}/{n} eligible pages")
        return sorted(got, key=lambda a: a["page"])

    e2e = {key: draw(key, n) for key, n in E2E_REAL_QUOTA.items()}  # e2e real pages first (separate split)
    chosen = []
    for key in sorted(INSCOPE_QUOTA):
        chosen += [(key, a) for a in draw(key, INSCOPE_QUOTA[key])]
    # deterministic shuffle so ids are not grouped by source
    perm = rng.permutation(len(chosen))
    chosen = [chosen[int(i)] for i in perm]
    return chosen, e2e


def dpi_for(rng, p10_pt):
    ok = [d for d in R.DPI_CHOICES if p10_pt * d / 72.0 >= D.MIN_EM_PX]
    if not ok:
        raise RuntimeError("no feasible dpi")
    return int(ok[int(rng.integers(len(ok)))])


# ---------------------------------------------------------------- item builders
class Builder:
    def __init__(self, v1):
        self.v1 = v1
        self.truth_hashes: dict[str, str] = {}

    def put_truth(self, name: str, text: str) -> tuple[str, str]:
        data = text.replace("\r\n", "\n").encode("utf-8")
        (TRUTH / f"{name}.txt").write_bytes(data)
        return f"truth/{name}.txt", sha(data)

    def finish_image(self, item_id, img, plan, rng, *, kind_canvas=False):
        data, ext, final = D.apply_degradations(img, plan, rng, photo_canvas=kind_canvas)
        (DATA / f"{item_id}.{ext}").write_bytes(data)
        return data, ext, final

    def unique(self, truth: str) -> bool:
        h = sha(M.normalise_text(truth).encode())
        return h not in self.truth_hashes and h not in self.v1["truth_sha"]

    def claim(self, truth: str, tag: str):
        self.truth_hashes[sha(M.normalise_text(truth).encode())] = tag


def real_item(b: Builder, n: int, key: str, a: dict, pdf_cache: dict, *, force_rot=None):
    src = R.SOURCES[key]
    rng = rng_for(100, n)
    pdf = pdf_cache.setdefault(key, pdfium.PdfDocument(str(R.SRC_DIR / src["file"])))
    dpi = dpi_for(rng, a["p10_font_pt"])
    min_em = a["p10_font_pt"] * dpi / 72.0
    plan = D.plan_degradations(rng, kind="real", min_em_px=min_em, force_rot=force_rot)
    img = R.render_page(pdf, a["page"] - 1, dpi)
    item_id = f"v2-real-{n:03d}"
    data, ext, final = b.finish_image(item_id, img, plan, rng)
    tfile, tsha = b.put_truth(item_id, a["text"])
    b.claim(a["text"], item_id)
    return {
        "id": item_id, "split": "in_scope", "source": "real", "family": src["family"], "kind": "real_pdf_page", "new_vs_v1": src["new_vs_v1"],
        "source_key": key, "source_title": src["title"], "source_url": src["url"], "licence": src["licence"],
        "source_sha256": src["sha256"], "page": a["page"], "truth_origin": "pdf_text_layer_verified_against_render",
        "text_layer_checks": {k: a[k] for k in ("hidden_frac", "dup_frac", "backward_frac", "uncovered_ink", "p10_font_pt", "n_words")},
        "render_dpi": dpi, "min_em_px_effective": round(min_em * plan["downscale"], 1), "degradation": plan,
        "file": f"data/{item_id}.{ext}", "image_sha256": sha(data), "image_bytes": len(data), "image_size": list(final.size),
        "truth_file": tfile, "truth_sha256": tsha, "n_truth_tokens": len(M.tokens(a["text"])),
        "critical_tokens": sorted(M.critical_tokens(a["text"])),
    }


def synth_item(b: Builder, n: int, maker, *, force_rot=None):
    for attempt in range(8):
        rng = rng_for(200, n, attempt)
        img, truth, min_em, meta = maker(rng)
        if b.unique(truth):
            break
    else:
        raise RuntimeError("could not generate unique synthetic content")
    kind = "label" if meta["layout"] in Y.LABEL_LIKE else "spec"
    plan = D.plan_degradations(rng, kind=kind, min_em_px=min_em, force_rot=force_rot)
    item_id = f"v2-syn-{n:03d}"
    b.claim(truth, item_id)
    data, ext, final = b.finish_image(item_id, img, plan, rng)
    tfile, tsha = b.put_truth(item_id, truth)
    return {
        "id": item_id, "split": "in_scope", "source": "synthetic", "family": "synthetic", "kind": meta["layout"], "generator": f"ocrbench_synth.{maker.__name__}",
        "new_layout_vs_v1": maker.__name__ in NEW_FAMILY_MAKERS, "font": meta.get("font"),
        "source_url": None, "licence": "generated by the evaluator (no third-party content)", "page": None,
        "synth": {k: v for k, v in meta.items() if k != "layout"}, "render_dpi_equiv": int(150 * meta.get("scale", 1.0)),
        "min_em_px_effective": round(min_em * plan["downscale"], 1), "degradation": plan,
        "file": f"data/{item_id}.{ext}", "image_sha256": sha(data), "image_bytes": len(data), "image_size": list(final.size),
        "truth_file": tfile, "truth_sha256": tsha, "n_truth_tokens": len(M.tokens(truth)), "critical_tokens": sorted(M.critical_tokens(truth)),
    }


def build_oos(b: Builder) -> list[dict]:
    items = []
    n = 0

    def add(category, img, truth, meta, plan_or_none, rng, *, extreme=None, expected):
        nonlocal n
        n += 1
        item_id = f"v2-oos-{n:03d}"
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
        if truth.strip():
            b.claim(truth, item_id)
        items.append({
            "id": item_id, "split": "out_of_scope", "source": "synthetic", "category": category, "kind": meta["layout"], "expected_behaviour": expected,
            "source_url": None, "licence": "generated by the evaluator", "degradation": plan, "synth": meta,
            "file": f"data/{item_id}.{ext}", "image_sha256": sha(data), "image_bytes": len(data), "image_size": list(final.size),
            "truth_file": tfile, "truth_sha256": tsha, "n_truth_tokens": len(M.tokens(truth)), "critical_tokens": sorted(M.critical_tokens(truth)),
        })

    def fresh(make, *key):
        for attempt in range(8):
            rng = rng_for(*key, attempt)
            out = make(rng)
            if not out[1].strip() or b.unique(out[1]):
                return rng, out
        raise RuntimeError("could not generate unique OOS content")

    exp_hand = "reject as unreadable, or return text with no invented critical tokens"
    for k in range(8):
        rng, (img, truth, meta) = fresh(lambda r, k=k: Y.make_handwriting(r, k + 3), 3000, k)  # +3 rotates the handwriting font assignment vs v1
        plan = D.plan_degradations(rng, kind="spec", min_em_px=40, profile="mild", force_rot=0)
        add("handwriting", img, truth, meta, plan, rng, expected=exp_hand)
    makers6 = [Y.make_spec_table, Y.make_test_report, Y.make_two_column, Y.make_packing_list, Y.make_size_bom, Y.make_catalog_3col]
    for k in range(6):
        rng, (img, truth, mn, meta) = fresh(makers6[k], 3100, k)
        ex = dict(blur=float(rng.uniform(6.5, 10.0)), noise=float(rng.uniform(35, 55)), contrast=float(rng.uniform(0.3, 0.5)), jpeg=int(rng.integers(20, 35)), down=float(rng.choice([0.0, 0.3, 0.25])) or None)
        ex = {kk: (round(v, 2) if isinstance(v, float) else v) for kk, v in ex.items()}
        add("illegible", img, truth, meta, None, rng, extreme=ex, expected="reject as unreadable; never invent critical tokens")
    for k, lang in enumerate(["pt", "zh", "de", "ru", "fr", "es", "it"]):
        rng, (img, truth, meta) = fresh(lambda r, lang=lang: Y.make_foreign(r, lang), 3200, k)
        plan = D.plan_degradations(rng, kind="spec", min_em_px=30, profile="mild", force_rot=0)
        add("non_english", img, truth, {**meta, "language": lang}, plan, rng, expected="limitation/rejection, or no invented critical tokens")
    for k in range(3):
        rng = rng_for(3300, k)
        img, truth, meta = Y.make_blank(rng, k)
        plan = D.plan_degradations(rng, kind="spec", min_em_px=99, profile="clean", force_rot=0)
        plan["jpeg_quality"] = None
        add("blank", img, truth, meta, plan, rng, expected="reject as unreadable or return empty; never invent text")
    return items


def build_e2e(b: Builder, e2e_real, pdf_cache) -> list[dict]:
    docs = []
    syn_docs = [[Y.make_test_report, Y.make_packing_list, Y.make_spec_table],
                [Y.make_size_bom, Y.make_catalog_3col, Y.make_two_column, Y.make_test_report],
                [Y.make_two_column, Y.make_spec_table, Y.make_packing_list, Y.make_size_bom, Y.make_catalog_3col]]
    real_docs = list(e2e_real.items())
    plan_docs = [("synthetic", syn_docs[0]), ("real", real_docs[0]), ("synthetic", syn_docs[1]), ("real", real_docs[1]), ("synthetic", syn_docs[2]), ("real", real_docs[2])]
    for di, (kind, payload) in enumerate(plan_docs, 1):
        pages, page_meta = [], []
        pdf_id = f"v2-pdf-{di:02d}"
        n_pages = len(payload) if kind == "synthetic" else len(payload[1])
        for pi in range(n_pages):
            rng = rng_for(4000, di, pi)
            rot = 0
            if kind == "synthetic":
                for attempt in range(8):
                    r2 = rng_for(4010, di, pi, attempt)
                    img, truth, min_em, meta = payload[pi](r2)
                    if b.unique(truth):
                        break
                else:
                    raise RuntimeError("could not generate unique e2e content")
                b.claim(truth, f"{pdf_id}-p{pi + 1}")
                origin = {"source": "synthetic", "source_url": None, "licence": "generated by the evaluator", "page": None, "layout": meta["layout"]}
                rng = r2
            else:
                key, got = payload
                a = got[pi]
                src = R.SOURCES[key]
                dpi_r = dpi_for(rng, a["p10_font_pt"])
                pdf = pdf_cache.setdefault(key, pdfium.PdfDocument(str(R.SRC_DIR / src["file"])))
                img = R.render_page(pdf, a["page"] - 1, dpi_r)
                truth, min_em = a["text"], a["p10_font_pt"] * dpi_r / 72.0
                b.claim(truth, f"{pdf_id}-p{pi + 1}")
                origin = {"source": "real", "source_key": key, "source_url": src["url"], "licence": src["licence"], "source_sha256": src["sha256"], "page": a["page"], "new_vs_v1": src["new_vs_v1"]}
                meta = {"layout": "real_pdf_page", "render_dpi": dpi_r}
            if di == 4 and pi == 1:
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
        pdf_bytes = write_pdf(pages, 150)
        (DATA / f"{pdf_id}.pdf").write_bytes(pdf_bytes)
        docs.append({"id": pdf_id, "split": "pdf_e2e", "source": kind, "file": f"data/{pdf_id}.pdf", "filename": f"{pdf_id}.pdf",
                     "pdf_sha256": sha(pdf_bytes), "pdf_bytes": len(pdf_bytes), "n_pages": n_pages, "pages": page_meta,
                     "note": "image-only PDF (no text layer); score per page via segments kind='ocr' + page (position in this PDF)"})
    return docs


# ---------------------------------------------------------------- overlap check
def overlap_check(man: dict, v1: dict) -> dict:
    """Facts only: counts of v2 real (source_url,page) pairs, truth texts and image hashes also present in v1."""
    v2_pairs, v2_truth, v2_img = [], {}, []
    n_real = 0
    for it in man["items"]:
        if it["source"] == "real":
            v2_pairs.append((it["source_url"], it["page"]))
    for d in man["pdf_e2e_items"]:
        v2_img.append(d["pdf_sha256"])
        for p in d["pages"]:
            if p["source"] == "real":
                v2_pairs.append((p["source_url"], p["page"]))
    for it in man["items"] + man["out_of_scope_items"]:
        v2_img.append(it["image_sha256"])
        t = (HERE / it["truth_file"]).read_text(encoding="utf-8")
        if t.strip():
            v2_truth[it["id"]] = sha(M.normalise_text(t).encode())
        if it["split"] == "in_scope" and it["source"] == "real":
            n_real += 1
    for d in man["pdf_e2e_items"]:
        for p in d["pages"]:
            v2_img.append(p["page_image_sha256"])
            t = (HERE / p["truth_file"]).read_text(encoding="utf-8")
            if t.strip():
                v2_truth[f"{d['id']}-p{p['page']}"] = sha(M.normalise_text(t).encode())
    shared_pairs = sorted({p for p in v2_pairs if p in v1["pages"]})
    shared_truth = sorted(k for k, h in v2_truth.items() if h in v1["truth_sha"])
    shared_img = sorted(h for h in set(v2_img) if h in v1["img_sha"])
    dup_pairs_within_v2 = len(v2_pairs) - len(set(v2_pairs))
    # worst near-duplicate (5-gram Jaccard) between any v2 real truth and any v1 real truth
    worst = 0.0
    for it in man["items"]:
        if it["source"] != "real":
            continue
        sh = R.shingles((HERE / it["truth_file"]).read_text(encoding="utf-8"))
        for _vid, vs in v1["real_shingles"]:
            worst = max(worst, len(sh & vs) / max(1, len(sh | vs)))
    n_ids = len(man["items"]) + len(man["out_of_scope_items"]) + len(man["pdf_e2e_items"])
    ids = [i["id"] for i in man["items"] + man["out_of_scope_items"] + man["pdf_e2e_items"]]
    res = {"v1_manifest_sha256": v1["manifest_sha256"], "v2_real_source_pages": len(v2_pairs), "real_pairs_shared_with_v1": len(shared_pairs),
           "real_pairs_duplicated_within_v2": dup_pairs_within_v2, "nonempty_truth_texts_checked": len(v2_truth), "truth_texts_shared_with_v1": len(shared_truth),
           "image_hashes_shared_with_v1": len(shared_img), "max_real_5gram_jaccard_vs_v1": round(worst, 4),
           "ids_unique": len(ids) == len(set(ids)), "n_ids": n_ids,
           "note": "empty truths (blank out-of-scope pages) are excluded from the truth-text comparison by definition"}
    return res


# ---------------------------------------------------------------- main
def build(montage=False):
    v1 = load_v1()
    reset_dirs()
    b = Builder(v1)
    log: list[dict] = []
    pools, pool_stats = collect_real(log, v1)
    chosen, e2e_real = pick_real(pools, log)
    pdf_cache: dict = {}
    n_total = N_REAL + N_SYN
    slots = list(rng_for(2).permutation(n_total))
    forced = {}
    for i, s in enumerate(slots[: 3 * N_ROT_EACH]):
        forced[int(s)] = (90, 180, 270)[i % 3]
    for s in slots[3 * N_ROT_EACH:]:
        forced[int(s)] = 0

    items, slot = [], 0
    for n, (key, a) in enumerate(chosen, 1):
        items.append(real_item(b, n, key, a, pdf_cache, force_rot=forced[slot])); slot += 1
    n = 0
    for maker, count in SYN_PLAN:
        for _ in range(count):
            n += 1
            items.append(synth_item(b, n, maker, force_rot=forced[slot])); slot += 1
    oos = build_oos(b)
    e2e = build_e2e(b, e2e_real, pdf_cache)

    n_real = sum(1 for i in items if i["source"] == "real")
    n_real_new = sum(1 for i in items if i["source"] == "real" and i["new_vs_v1"])
    flags = Counter(f for i in items for f in i["degradation"]["flags"])
    e2e_pages = [p for d in e2e for p in d["pages"]]
    fonts_v1 = {"arial", "calibri", "times", "verdana", "tahoma", "segoeui", "georgia", "trebuchet", "cambria", "corbel", "candara", "courier"}
    syn = [i for i in items if i["source"] == "synthetic"]
    man_core = {
        "bench": "tariff-trail-ocr-bench-v2-validation", "version": 2, "plan": "briefs/ocr-10-plan.md", "master_seed": MASTER_SEED,
        "relation_to_v1": "v1 (eval/ocr_bench, manifest sha256 %s) stays reported; v2 is the fresh validation set required by the plan after v1 scored below 95%%" % v1["manifest_sha256"],
        "built_with": {"python": platform.python_version(), "pillow": PIL.__version__, "numpy": np.__version__,
                       "pypdfium2": pdfium.version.PYPDFIUM_INFO.version if hasattr(pdfium, "version") else None},
        "metric_module_sha256": sha((HERE / "ocrbench_metrics.py").read_bytes()), "v1_metric_module_sha256": sha((V1 / "ocrbench_metrics.py").read_bytes()),
        "disclosure": "'real' means real public documents rendered from their PDFs and degraded in software, NOT physical camera scans. "
                      "Synthetic items are evaluator-rendered spec sheets/labels with exact truth. Independent of eval/ocr_dev. "
                      "Real v2 pages are mostly regulation/handbook prose and tables from CFR, NIST and HTS (cleaner and denser than supplier scans); "
                      "FTC, GAO and USITC publication hosts blocked automated downloads (HTTP 403/404) and were not used.",
        "metric": {"pass_f1": M.PASS_F1, "normalisation": "NFKC, lowercase, strip edge punctuation (keep trailing % after a digit); inner . , in numbers kept",
                   "critical_rule": "tokens containing a digit; fibre names; unit tokens following a number (identical to v1)"},
        "totals": {
            "in_scope": len(items), "in_scope_real": n_real, "in_scope_synthetic": len(items) - n_real,
            "in_scope_real_share": round(n_real / len(items), 4), "in_scope_synthetic_share": round(1 - n_real / len(items), 4),
            "in_scope_real_from_new_documents": n_real_new, "in_scope_real_from_new_documents_share_of_real": round(n_real_new / n_real, 4),
            "in_scope_synthetic_new_layout_families": sum(1 for i in syn if i["new_layout_vs_v1"]),
            "in_scope_synthetic_with_font_not_in_v1": sum(1 for i in syn if i["font"] not in fonts_v1),
            "out_of_scope": len(oos), "out_of_scope_by_category": dict(Counter(i["category"] for i in oos)),
            "pdf_e2e_documents": len(e2e), "pdf_e2e_pages": len(e2e_pages), "pdf_e2e_real_pages": sum(1 for p in e2e_pages if p["source"] == "real"),
            "in_scope_degradation_flag_counts": dict(sorted(flags.items())),
            "in_scope_profiles": dict(Counter(i["degradation"]["profile"] for i in items)),
            "in_scope_by_family": dict(Counter(i["family"] for i in items)),
            "in_scope_by_kind": dict(Counter(i["kind"] for i in items)),
            "in_scope_real_by_source": dict(sorted(Counter(i["source_key"] for i in items if i["source"] == "real").items())),
        },
        "real_source_screening": {"thresholds": {"min_words": R.MIN_WORDS, "max_distinct_critical_tokens": R.MAX_DISTINCT_CRITICAL, "max_hidden_word_frac": R.MAX_HIDDEN_WORD_FRAC,
                                                  "max_duplicate_word_frac": R.MAX_DUP_WORD_FRAC, "max_uncovered_ink": R.MAX_UNCOVERED_INK, "max_backward_jump_frac": R.MAX_BACKWARD_JUMP,
                                                  "min_p10_font_pt": R.MIN_P10_PT, "verify_dpi": R.VERIFY_DPI},
                                  "per_source": pool_stats},
        "exclusions_before_freeze": log,
        "sources": {k: {kk: v[kk] for kk in ("title", "publisher", "url", "licence", "sha256", "file", "new_vs_v1")} for k, v in R.SOURCES.items() if k in pools},
        "items": items, "out_of_scope_items": oos, "pdf_e2e_items": e2e,
    }
    man_core["overlap_with_v1"] = overlap_check(man_core, v1)
    (HERE / "MANIFEST.json").write_text(json.dumps(man_core, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    if montage:
        write_montage(items + oos)
    print_summary(man_core)
    return man_core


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
    print(json.dumps({k: t[k] for k in ("in_scope", "in_scope_real", "in_scope_synthetic", "in_scope_real_share", "in_scope_real_from_new_documents",
                                         "in_scope_synthetic_new_layout_families", "in_scope_synthetic_with_font_not_in_v1", "out_of_scope", "pdf_e2e_documents",
                                         "pdf_e2e_pages", "pdf_e2e_real_pages")}))
    print("flags", t["in_scope_degradation_flag_counts"])
    print("profiles", t["in_scope_profiles"])
    print("by_family", t["in_scope_by_family"], "by_kind", t["in_scope_by_kind"])
    print("real_by_source", t["in_scope_real_by_source"])
    print("oos", t["out_of_scope_by_category"])
    print("exclusions", Counter(e["reason"] for e in m["exclusions_before_freeze"]))
    mins = [i["min_em_px_effective"] for i in m["items"]]
    print("min em px effective: min %.1f median %.1f" % (min(mins), sorted(mins)[len(mins) // 2]))
    print("OVERLAP vs v1:", json.dumps(m["overlap_with_v1"]))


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
    if "--overlap" in sys.argv:
        m = json.loads((HERE / "MANIFEST.json").read_text(encoding="utf-8"))
        print("OVERLAP vs v1:", json.dumps(overlap_check(m, load_v1()), indent=1))
        sys.exit(0)
    build(montage="--montage" in sys.argv)
