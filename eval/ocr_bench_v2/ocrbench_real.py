"""Real-document pool for OCR bench v2: US-government public-domain PDFs with clean text layers (fresh sources).

Same screening code/thresholds as v1 (ocr_bench/ocrbench_real.py: analyse_page, clean_truth, shingles, render_page).
Truth = the page text layer, but only after per-page verification that the layer matches the rendered page.
Only HTTPS downloads from official government hosts; every file is sha256-pinned.
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
import urllib.request
from pathlib import Path

import numpy as np
import pypdfium2 as pdfium

import ocrbench_metrics as M

HERE = Path(__file__).resolve().parent
SRC_DIR = HERE / "sources"
V1_SRC_DIR = HERE.parent / "ocr_bench" / "sources"   # read-only cache of v1 downloads (sha-checked before use)

USA_GOV = "US federal government work: public domain under 17 U.S.C. 105"
GOVINFO_CFR = "https://www.govinfo.gov/content/pkg/CFR-2023-{t}/pdf/CFR-2023-{t}-{p}.pdf"
HTS = "https://hts.usitc.gov/reststop/file?release=currentRelease&filename=Chapter%20{n}"


SOURCES: dict = {
    "cfr16_303": dict(file="cfr_16_303.pdf", family="cfr", publisher="GPO govinfo (Code of Federal Regulations, 2023 ed.)", new_vs_v1=True,
        title="16 CFR Part 303 Rules and Regulations under the Textile Fiber Products Identification Act",
        url=GOVINFO_CFR.format(t="title16-vol1", p="part303"), sha256="394f3b8968c3d089cf75ed0b5b251e38b23def4ed020c7d3964523043bb20179", licence=USA_GOV),
    "cfr16_423": dict(file="cfr_16_423.pdf", family="cfr", publisher="GPO govinfo (Code of Federal Regulations, 2023 ed.)", new_vs_v1=True,
        title="16 CFR Part 423 Care Labeling of Textile Wearing Apparel and Certain Piece Goods",
        url=GOVINFO_CFR.format(t="title16-vol1", p="part423"), sha256="e0702d044d08212a4927d0a227d8b306bbdd2643a02c175421d798ca957a915b", licence=USA_GOV),
    "cfr16_300": dict(file="cfr_16_300.pdf", family="cfr", publisher="GPO govinfo (Code of Federal Regulations, 2023 ed.)", new_vs_v1=True,
        title="16 CFR Part 300 Rules and Regulations under the Wool Products Labeling Act of 1939",
        url=GOVINFO_CFR.format(t="title16-vol1", p="part300"), sha256="8da12e069ba2425ad1170db64f00f4ef1a3e68e3a24f8e2ab2706e0eef7f1762", licence=USA_GOV),
    "cfr16_301": dict(file="cfr_16_301.pdf", family="cfr", publisher="GPO govinfo (Code of Federal Regulations, 2023 ed.)", new_vs_v1=True,
        title="16 CFR Part 301 Rules and Regulations under the Fur Products Labeling Act",
        url=GOVINFO_CFR.format(t="title16-vol1", p="part301"), sha256="d3117fcb7ea39f760dc617ce4326b4d66d0e24383c06a79c4b8ce08d2ee3d5c7", licence=USA_GOV),
    "cfr19_134": dict(file="cfr_19_134.pdf", family="cfr", publisher="GPO govinfo (Code of Federal Regulations, 2023 ed.)", new_vs_v1=True,
        title="19 CFR Part 134 Country of Origin Marking",
        url=GOVINFO_CFR.format(t="title19-vol1", p="part134"), sha256="13ec6707b3e8195c66ad9036c842d6e75080ccbc0a617445fc34241dbf89323c", licence=USA_GOV),
    "cfr19_102": dict(file="cfr_19_102.pdf", family="cfr", publisher="GPO govinfo (Code of Federal Regulations, 2023 ed.)", new_vs_v1=True,
        title="19 CFR Part 102 Rules of Origin",
        url=GOVINFO_CFR.format(t="title19-vol1", p="part102"), sha256="e539cbacc3eb8d31be037a482778b56251c00739659c253543ad6454092ac133", licence=USA_GOV),
    "cfr16_1610": dict(file="cfr_16_1610.pdf", family="cfr", publisher="GPO govinfo (Code of Federal Regulations, 2023 ed.)", new_vs_v1=True,
        title="16 CFR Part 1610 Standard for the Flammability of Clothing Textiles",
        url=GOVINFO_CFR.format(t="title16-vol2", p="part1610"), sha256="c3bb00e5a81615760675e31d73d9f8503cb5adaa9676abf65b485acc6561babe", licence=USA_GOV),
    "cfr16_1500": dict(file="cfr_16_1500.pdf", family="cfr", publisher="GPO govinfo (Code of Federal Regulations, 2023 ed.)", new_vs_v1=True,
        title="16 CFR Part 1500 Hazardous Substances and Articles; Administration and Enforcement Regulations",
        url=GOVINFO_CFR.format(t="title16-vol2", p="part1500"), sha256="57fc780d4f2c72a95b10a23a826d4ebd8b0933e99b4ff16c5b3333ba8f549f24", licence=USA_GOV),
    "cfr21_101": dict(file="cfr_21_101.pdf", family="cfr", publisher="GPO govinfo (Code of Federal Regulations, 2023 ed.)", new_vs_v1=True,
        title="21 CFR Part 101 Food Labeling",
        url=GOVINFO_CFR.format(t="title21-vol2", p="part101"), sha256="05999f6b13b86a5dbf497efd2b9168e882a2759161f9de471612e9a6504cd0b9", licence=USA_GOV),
    "nist_sp811": dict(file="nist_sp811.pdf", family="nist", publisher="NIST", new_vs_v1=True,
        title="NIST Special Publication 811: Guide for the Use of the International System of Units (SI), 2008 ed.",
        url="https://nvlpubs.nist.gov/nistpubs/Legacy/SP/nistspecialpublication811e2008.pdf", sha256="788dd8f0bcb0ec06e40c300690266742532a7e760a93be57764b77ed0ef3482f",
        licence="NIST publication, US federal government work: public domain (17 U.S.C. 105)"),
    "nist_hb130_2023": dict(file="nist_hb130_2023.pdf", family="nist", publisher="NIST", new_vs_v1=True,
        title="NIST Handbook 130: Uniform Laws and Regulations in the Areas of Legal Metrology and Engine Fuel Quality, 2023 ed.",
        url="https://nvlpubs.nist.gov/nistpubs/hb/2023/NIST.HB.130-2023.pdf", sha256="407779eb4c95ee1d93b074cc0c9f98a99ccfabbd7b509e85bc6a5fda239f947f",
        licence="NIST publication, US federal government work: public domain (17 U.S.C. 105)"),
    "hts_ch51": dict(file="hts_ch51.pdf", family="hts", publisher="USITC", new_vs_v1=True,
        title="Harmonized Tariff Schedule of the United States (current release), Chapter 51 Wool and fine animal hair",
        url=HTS.format(n=51), sha256="a04f8d43205cff4f73dbfd6e269931c0971258f62dce2d605eee1abb3fb70c03", licence=USA_GOV),
    "hts_ch54": dict(file="hts_ch54.pdf", family="hts", publisher="USITC", new_vs_v1=True,
        title="Harmonized Tariff Schedule of the United States (current release), Chapter 54 Man-made filaments",
        url=HTS.format(n=54), sha256="6d3f78ed47199c8418db7433ab22958923adcf2e71ef5d1ae5a2da36d0d19397", licence=USA_GOV),
    "hts_ch55": dict(file="hts_ch55.pdf", family="hts", publisher="USITC", new_vs_v1=True,
        title="Harmonized Tariff Schedule of the United States (current release), Chapter 55 Man-made staple fibres",
        url=HTS.format(n=55), sha256="6917cfbe48364be054dfa9a0ad17b2b307150af810e1070a26a0a3f65b2e54ec", licence=USA_GOV),
    "hts_ch56": dict(file="hts_ch56.pdf", family="hts", publisher="USITC", new_vs_v1=True,
        title="Harmonized Tariff Schedule of the United States (current release), Chapter 56 Wadding, felt, nonwovens",
        url=HTS.format(n=56), sha256="cfdaabc14a41d0a04e78da8a13fb768e6a2a4bbe0e8331d5ed73d680169b33a6", licence=USA_GOV),
    "hts_ch58": dict(file="hts_ch58.pdf", family="hts", publisher="USITC", new_vs_v1=True,
        title="Harmonized Tariff Schedule of the United States (current release), Chapter 58 Special woven fabrics, tufted, lace",
        url=HTS.format(n=58), sha256="23154b20320b8e3b4956221a60c0b85301061b7de886e05abc84b53949a6f4de", licence=USA_GOV),
    "hts_ch59": dict(file="hts_ch59.pdf", family="hts", publisher="USITC", new_vs_v1=True,
        title="Harmonized Tariff Schedule of the United States (current release), Chapter 59 Impregnated, coated textile fabrics",
        url=HTS.format(n=59), sha256="643ae5241c7c1aa416d242ff3cc24a9de1e96e0c2d5b7e309b5665020029babd", licence=USA_GOV),
    "hts_ch60": dict(file="hts_ch60.pdf", family="hts", publisher="USITC", new_vs_v1=True,
        title="Harmonized Tariff Schedule of the United States (current release), Chapter 60 Knitted or crocheted fabrics",
        url=HTS.format(n=60), sha256="f1730e725c50ecd0d13b597a8208f865629d3509c8773f51109399d36210c269", licence=USA_GOV),
    "hts_ch63": dict(file="hts_ch63.pdf", family="hts", publisher="USITC", new_vs_v1=True,
        title="Harmonized Tariff Schedule of the United States (current release), Chapter 63 Other made up textile articles",
        url=HTS.format(n=63), sha256="8f7d1ed83ae93d68d095d8a61a57d8343126e3dcb0f518ad7eec472c3fba9267", licence=USA_GOV),
}


# A few documents already used by v1 are reused ONLY for pages that do not appear in the v1 manifest (checked by build_v2.py).
# Their definitions are loaded from the v1 module (same URL + sha256 pin), flagged new_vs_v1=False.
V1_REUSE = ("cbp_marking_apparel", "cbp_childrens_apparel", "cbp_coated_apparel", "cbp_textile_rules_origin", "cbp_nafta_textiles",
            "cpsc_apparel_highlights", "cpsc_guide_apparel", "nist_sp1181")


def _load_v1_sources() -> dict:
    import importlib.util
    spec = importlib.util.spec_from_file_location("ocrbench_real_v1", HERE.parent / "ocr_bench" / "ocrbench_real.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.SOURCES


for _k, _v in _load_v1_sources().items():
    if _k in V1_REUSE:
        SOURCES[_k] = {**_v, "new_vs_v1": False}


# pre-freeze eligibility thresholds (documented in MANIFEST; chosen before measuring any engine)
MIN_WORDS = 120
MAX_DISTINCT_CRITICAL = 100
MAX_HIDDEN_WORD_FRAC = 0.01
MAX_DUP_WORD_FRAC = 0.01
MAX_UNCOVERED_INK = 0.30
MAX_BACKWARD_JUMP = 0.12
MIN_P10_PT = 6.0  # exclude micro-print (e.g. HTS rate tables at ~4-5 pt): outside the 'body text >= ~8 pt @150 dpi' scope
VERIFY_DPI = 100
DPI_CHOICES = (150, 170, 200, 220, 250)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def ensure_sources(keys=None) -> dict:
    SRC_DIR.mkdir(exist_ok=True)
    out = {}
    for key, s in SOURCES.items():
        if keys and key not in keys:
            continue
        path = SRC_DIR / s["file"]
        v1p = V1_SRC_DIR / s["file"]
        if not path.exists() and not s.get("new_vs_v1", True) and v1p.exists() and sha256_bytes(v1p.read_bytes()) == s["sha256"]:
            path.write_bytes(v1p.read_bytes())  # identical, sha-checked copy of the v1 download
        if not path.exists():
            req = urllib.request.Request(s["url"], headers={"User-Agent": "Mozilla/5.0 (research; tariff-trail-eval)"})
            with urllib.request.urlopen(req, timeout=120) as r:  # official site only (see SOURCES)
                path.write_bytes(r.read())
        got = sha256_bytes(path.read_bytes())
        if got != s["sha256"]:
            raise RuntimeError(f"source {key} sha256 mismatch: have {got}, pinned {s['sha256']} (source changed upstream?)")
        out[key] = path
    return out


_BAD = re.compile("[\u0000-\u0008\u000b\u000c\u000e-\u001f­￾￿​-‏  ]")


def clean_truth(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x02", "")
    text = _BAD.sub("", text)
    text = re.sub(r"[ \t ]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text)
    return "\n".join(l.strip() for l in text.split("\n") if l.strip())


def analyse_page(pdf: pdfium.PdfDocument, idx: int) -> dict:
    """Verify one page's text layer against its render. Returns {'ok': bool, 'reason': str|None, ...stats}."""
    page = pdf[idx]
    info: dict = {"page": idx + 1, "ok": False, "reason": None}
    if page.get_rotation() != 0:
        info["reason"] = "page_rotation_flag"
        return info
    tp = page.get_textpage()
    n = tp.count_chars()
    full = tp.get_text_range()
    if n == 0 or len(full) != n:
        info["reason"] = "no_text_layer" if n == 0 else "char_index_mismatch"
        return info
    truth = clean_truth(full)
    toks = M.tokens(truth)
    info["n_words"] = len(toks)
    if len(toks) < MIN_WORDS:
        info["reason"] = "too_few_words"
        return info
    crit = M.critical_tokens(toks)
    info["n_critical"] = len(crit)
    if len(crit) > MAX_DISTINCT_CRITICAL:
        info["reason"] = "too_many_critical_tokens"
        return info
    if "�" in full or re.search("[-]", full):
        info["reason"] = "private_use_or_replacement_chars"
        return info
    W, H = page.get_size()
    l0, b0, r0, t0 = page.get_cropbox()
    scale = VERIFY_DPI / 72.0
    gray = np.asarray(page.render(scale=scale, grayscale=True, may_draw_forms=False).to_pil().convert("L"), dtype=np.uint8)
    gh, gw = gray.shape
    # words from char boxes
    sizes, words, cur = [], [], []
    for i, ch in enumerate(full):
        if ch.isspace() or ch in "\x02":
            if cur:
                words.append(cur); cur = []
            continue
        try:
            box = tp.get_charbox(i)
        except Exception:
            continue
        if ch.isalnum():
            lb = tp.get_charbox(i, loose=True)  # full-line-height box; /1.15 ~ em size (pdfium font size ignores the CTM)
            if lb[3] > lb[1]:
                sizes.append((lb[3] - lb[1]) / 1.15)
        cur.append((i, ch, box))
    if cur:
        words.append(cur)
    hidden = dup = back = 0
    covered = np.zeros_like(gray, dtype=bool)
    seen: dict = {}
    prev_y = None
    line_h = 12.0
    for w in words:
        xs0 = min(b[0] for _, _, b in w); xs1 = max(b[2] for _, _, b in w)
        ys0 = min(b[1] for _, _, b in w); ys1 = max(b[3] for _, _, b in w)
        px0 = int(max(0, np.floor((xs0 - l0) * scale) - 1)); px1 = int(min(gw, np.ceil((xs1 - l0) * scale) + 1))
        py0 = int(max(0, np.floor((t0 - ys1) * scale) - 1)); py1 = int(min(gh, np.ceil((t0 - ys0) * scale) + 1))
        if px1 <= px0 or py1 <= py0:
            hidden += 1
            continue
        covered[py0:py1, px0:px1] = True
        region = gray[py0:py1, px0:px1]
        if int(region.max()) - int(region.min()) < 60:
            hidden += 1
        key = ("".join(c for _, c, _ in w), round(xs0 / 2), round(ys0 / 2))
        if key in seen:
            dup += 1
        seen[key] = True
        yc = (ys0 + ys1) / 2
        if prev_y is not None and yc - prev_y > 3 * line_h:  # PDF y grows upward: a big upward jump = backwards in reading order
            back += 1
        prev_y = yc
    ink = gray < 128
    total_ink = int(ink.sum())
    unc = float((ink & ~covered).sum()) / total_ink if total_ink else 1.0
    nw = max(1, len(words))
    info.update(hidden_frac=round(hidden / nw, 4), dup_frac=round(dup / nw, 4), backward_frac=round(back / nw, 4),
                uncovered_ink=round(unc, 3), p10_font_pt=round(float(np.percentile(sizes, 10)), 2) if sizes else 0.0,
                median_font_pt=round(float(np.median(sizes)), 2) if sizes else 0.0, text=truth)
    if total_ink < 2000:
        info["reason"] = "page_nearly_blank"
    elif hidden / nw > MAX_HIDDEN_WORD_FRAC:
        info["reason"] = "hidden_text_not_rendered"
    elif dup / nw > MAX_DUP_WORD_FRAC:
        info["reason"] = "duplicate_overlapping_text"
    elif unc > MAX_UNCOVERED_INK:
        info["reason"] = "large_non_text_content"
    elif back / nw > MAX_BACKWARD_JUMP:
        info["reason"] = "text_layer_order_not_reading_order"
    elif info["p10_font_pt"] < MIN_P10_PT:
        info["reason"] = "text_below_scope_size"
    else:
        info["ok"] = True
    return info


def shingles(text: str, k: int = 5) -> set:
    t = M.tokens(text)
    return {" ".join(t[i:i + k]) for i in range(max(1, len(t) - k + 1))}


def render_page(pdf: pdfium.PdfDocument, idx: int, dpi: float):
    return pdf[idx].render(scale=dpi / 72.0, may_draw_forms=False).to_pil().convert("RGB")
