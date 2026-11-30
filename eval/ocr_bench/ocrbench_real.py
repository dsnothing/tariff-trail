"""Real-document pool for the OCR bench: US-government public-domain PDFs with clean text layers.

Truth = the page text layer, but only after per-page verification that the layer matches the rendered page.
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

USA_GOV = "US federal government work: public domain under 17 U.S.C. 105"
SOURCES = {
    "hts_ch52": dict(
        file="hts_ch52.pdf", family="hts", publisher="USITC",
        title="Harmonized Tariff Schedule of the United States (current release), Chapter 52 Cotton",
        url="https://hts.usitc.gov/reststop/file?release=currentRelease&filename=Chapter%2052",
        sha256="ac8f53bca7aa7ac278c15727a162956ef5f14c19ed871192750e001446fd116d", licence=USA_GOV),
    "hts_ch61": dict(
        file="hts_ch61.pdf", family="hts", publisher="USITC",
        title="Harmonized Tariff Schedule of the United States (current release), Chapter 61 Knitted apparel",
        url="https://hts.usitc.gov/reststop/file?release=currentRelease&filename=Chapter%2061",
        sha256="1a1f94caaa46755fed815daaf9e699d2da6d07fc424f32c86783b1640564a4d8", licence=USA_GOV),
    "hts_ch62": dict(
        file="hts_ch62.pdf", family="hts", publisher="USITC",
        title="Harmonized Tariff Schedule of the United States (current release), Chapter 62 Woven apparel",
        url="https://hts.usitc.gov/reststop/file?release=currentRelease&filename=Chapter%2062",
        sha256="dece56c53be067d6055a738f842dab868bb12edf2401dd17471e0ae5bae953ad", licence=USA_GOV),
    "cbp_marking_apparel": dict(
        file="cbp_marking_apparel.pdf", family="cbp", publisher="CBP",
        title="CBP Informed Compliance: Marking Requirements for Wearing Apparel (2008)",
        url="https://www.cbp.gov/sites/default/files/assets/documents/2020-Feb/ICP-Marking-for-Wearing-Apparel-2008-Final.pdf",
        sha256="20e61153fe7e791fcd6be154db282ce62a7b4aed7d7ff1ca2c2618e73bab64b9", licence=USA_GOV),
    "cbp_apparel_terminology": dict(
        file="cbp_apparel_terminology.pdf", family="cbp", publisher="CBP",
        title="CBP Informed Compliance: Apparel Terminology under the HTSUS (2008)",
        url="https://www.cbp.gov/sites/default/files/assets/documents/2020-Feb/ICP-Apparel-Terminology-2008-Final.pdf",
        sha256="898e02fcbf0323076ba8e4b6e98556e6eb6118ffce9fbe5c48110c6ba66f4975", licence=USA_GOV),
    "cbp_childrens_apparel": dict(
        file="cbp_childrens_apparel.pdf", family="cbp", publisher="CBP",
        title="CBP Informed Compliance: Classification of Children's Apparel (2008)",
        url="https://www.cbp.gov/sites/default/files/assets/documents/2020-Feb/ICP-Childrens-Apparel-2008-Final.pdf",
        sha256="09fdc8d7905fc29dd737db986a9f2467d1b05865c874377e68c5244a78406873", licence=USA_GOV),
    "cbp_coated_apparel": dict(
        file="cbp_coated_apparel.pdf", family="cbp", publisher="CBP",
        title="CBP Informed Compliance: Classification of Coated and Water Resistant Apparel (2008)",
        url="https://www.cbp.gov/sites/default/files/assets/documents/2020-Feb/ICP-Coated-Water-Resistant-Apparel-2008-Final.pdf",
        sha256="c981dd4424f6872672c44ec2d8ba007522e986749cd00b1be4b70cf384a3307d", licence=USA_GOV),
    "cbp_textile_rules_origin": dict(
        file="cbp_textile_rules_origin.pdf", family="cbp", publisher="CBP",
        title="CBP Informed Compliance: Textile & Apparel Rules of Origin (2004)",
        url="https://www.cbp.gov/sites/default/files/assets/documents/2016-Apr/icp006r3_3.pdf",
        sha256="d0a3f9d553215972cbef4e814f2a156adeb902e5312dcef6e4cbe82018a7c4e3", licence=USA_GOV),
    "cbp_nafta_textiles": dict(
        file="cbp_nafta_textiles.pdf", family="cbp", publisher="CBP",
        title="CBP Informed Compliance: NAFTA for Textiles and Textile Articles (2008)",
        url="https://www.cbp.gov/sites/default/files/assets/documents/2016-Apr/icp003_3.pdf",
        sha256="e9b8d596d1e1cae44c09ea9ca172b482e0138c17681fdcd9e1812cafac8267f4", licence=USA_GOV),
    "cpsc_textiles_session": dict(
        file="cpsc_textiles_en.pdf", family="cpsc", publisher="CPSC",
        title="CPSC training session 4: Textiles (English)",
        url="https://www.cpsc.gov/s3fs-public/Session%204%20Textiles%20En.pdf",
        sha256="dffa4e17b1614656dae7032c0926da7960078d1deadbeac8671a849cf4fe07d7", licence=USA_GOV),
    "cpsc_apparel_highlights": dict(
        file="cpsc_apparel_highlights.pdf", family="cpsc", publisher="CPSC",
        title="CPSC Highlights of Apparel and Textile Requirements",
        url="https://www.cpsc.gov/s3fs-public/pdfs/blk_pdf_TextilesandApparel.pdf",
        sha256="91551b27279c4a4a3ff9cc57beaa82f530c01026d2b97ee3f3ef28c50d41af0d", licence=USA_GOV),
    "cpsc_guide_apparel": dict(
        file="cpsc_guide_apparel.pdf", family="cpsc", publisher="CPSC",
        title="CPSC Guide to United States Apparel and Household Textiles Requirements",
        url="https://www.cpsc.gov/s3fs-public/Guide-to-US-Apparel-and-Household-Textiles.pdf",
        sha256="47c75f7f43172ae485dc9fc98858f64f1550b8d65f487224b5373f74d7da57bc", licence=USA_GOV),
    "cpsc_1610_factsheet": dict(
        file="cpsc_1610_factsheet.pdf", family="cpsc", publisher="CPSC",
        title="CPSC Summary Information for Clothing Textiles, 16 CFR Part 1610",
        url="https://www.cpsc.gov/s3fs-public/1610-Fact-Sheet-Clothing-Textiles-English.pdf",
        sha256="4be1fa0b1054b6daa0e65f035abb6dbbf8133bf2ee248e5adb29d7d10c7999b4", licence=USA_GOV),
    "nist_sp1181": dict(
        file="nist_hb130.pdf", family="nist", publisher="NIST",
        title="NIST Special Publication 1181: Unit Pricing Guide (2015)",
        url="https://nvlpubs.nist.gov/nistpubs/specialpublications/NIST.SP.1181.pdf",
        sha256="8fb69e79ad31310aeea6562d2f7231d433b2b8eadad1f5e3d8bbb08ba19164f8",
        licence="NIST publication, US federal government work: public domain (17 U.S.C. 105)"),
}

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
