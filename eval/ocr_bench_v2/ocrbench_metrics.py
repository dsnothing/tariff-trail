"""Locked OCR-10 metric (briefs/ocr-10-plan.md). Shared by build.py and score.py.

Pure functions only: no engine calls, no file I/O.
"""
from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter

PASS_F1 = 0.95

# Plan: fibre names that are critical when they appear as a whole token.
FIBRES = frozenset(
    "cotton polyester elastane spandex nylon polyamide wool viscose rayon acrylic linen silk modal lyocell cashmere".split()
)
# Plan: units attached to numbers (gsm, g/m2, cm, kg ...). A unit token is critical when it follows a numeric token.
UNITS = frozenset("gsm g/m2 cm kg mm g oz lb lbs".split())

_ALNUM = re.compile(r"[^\W_]", re.UNICODE)
_HAS_DIGIT = re.compile(r"\d")


def _is_alnum(ch: str) -> bool:
    return bool(_ALNUM.match(ch))


def strip_edges(tok: str) -> str:
    """Strip punctuation at word edges. Keep a trailing '%' after a digit and a leading '.'/',' before a digit.

    Inner punctuation (4.5, 1,200, 6110.20, ST-4471, g/m2) is never touched.
    """
    n = len(tok)
    i = 0
    while i < n and not _is_alnum(tok[i]):
        if tok[i] in ".," and i + 1 < n and tok[i + 1].isdigit():
            break
        i += 1
    j = n
    while j > i and not _is_alnum(tok[j - 1]):
        if tok[j - 1] == "%" and j - 2 >= i and tok[j - 2].isdigit():
            break
        j -= 1
    return tok[i:j]


def normalise_text(text: str) -> str:
    return unicodedata.normalize("NFKC", text or "").lower()


def tokens(text: str) -> list[str]:
    """Normalised word tokens: NFKC, lowercase, whitespace split, edge punctuation stripped, empties dropped."""
    out = []
    for raw in normalise_text(text).split():
        t = strip_edges(raw)
        if t:
            out.append(t)
    return out


def is_numeric_like(tok: str) -> bool:
    return bool(_HAS_DIGIT.search(tok))


def critical_tokens(text_or_tokens) -> set[str]:
    """Critical tokens of a truth text (or of an already tokenised list).

    - any token containing a digit (numbers, percentages, decimals, HS/style/PO codes, attached units like 180gsm)
    - fibre names (whole token)
    - unit tokens (gsm, g/m2, cm, kg ...) that directly follow a numeric token
    """
    toks = tokens(text_or_tokens) if isinstance(text_or_tokens, str) else list(text_or_tokens)
    crit: set[str] = set()
    for k, t in enumerate(toks):
        if is_numeric_like(t):
            crit.add(t)
        elif t in FIBRES:
            crit.add(t)
        elif t in UNITS and k > 0 and is_numeric_like(toks[k - 1]):
            crit.add(t)
    return crit


def bag_f1(truth_tokens: list[str], out_tokens: list[str]) -> tuple[float, float, float]:
    """Order-insensitive multiset F1. Returns (f1, precision, recall)."""
    if not truth_tokens and not out_tokens:
        return 1.0, 1.0, 1.0
    if not truth_tokens or not out_tokens:
        return 0.0, 0.0, 0.0
    ct, co = Counter(truth_tokens), Counter(out_tokens)
    tp = sum((ct & co).values())
    if tp == 0:
        return 0.0, 0.0, 0.0
    p, r = tp / len(out_tokens), tp / len(truth_tokens)
    return 2 * tp / (len(truth_tokens) + len(out_tokens)), p, r  # == harmonic mean of p and r, without float drift at 0.95


def judge(truth_text: str, out_text: str | None, status: str) -> dict:
    """The locked per-item decision. status: 'ok' | 'unreadable' | 'error'. Only status 'ok' can pass."""
    tt = tokens(truth_text)
    crit = critical_tokens(tt)
    res = {
        "n_truth_tokens": len(tt),
        "n_critical": len(crit),
        "f1": 0.0, "precision": 0.0, "recall": 0.0,
        "critical_found": 0, "critical_missing": sorted(crit),
        "f1_ok": False, "critical_ok": False, "not_rejected": status == "ok",
        "passed": False,
    }
    if status != "ok" or out_text is None:
        res["critical_ok"] = False
        return res
    ot = tokens(out_text)
    f1, p, r = bag_f1(tt, ot)
    oset = set(ot)
    missing = sorted(c for c in crit if c not in oset)
    res.update(
        f1=f1, precision=p, recall=r,
        critical_found=len(crit) - len(missing), critical_missing=missing,
        f1_ok=f1 + 1e-12 >= PASS_F1, critical_ok=not missing,
    )
    res["passed"] = bool(res["f1_ok"] and res["critical_ok"] and res["not_rejected"])
    return res


def cer(truth_text: str, out_text: str) -> float | None:
    """Order-sensitive character error rate on NFKC-lowercased, whitespace-collapsed text (secondary only)."""
    from rapidfuzz.distance import Levenshtein

    a = " ".join(normalise_text(truth_text).split())
    b = " ".join(normalise_text(out_text or "").split())
    if not a:
        return None
    return Levenshtein.distance(a, b) / len(a)


def wilson(k: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if n <= 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / d, (c + h) / d)


def percentile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    s = sorted(values)
    if len(s) == 1:
        return s[0]
    pos = (len(s) - 1) * q
    lo, hi = int(math.floor(pos)), int(math.ceil(pos))
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


# ---- out-of-scope behaviour -------------------------------------------------
def invented_critical(truth_text: str, out_text: str) -> list[str]:
    """Critical-looking tokens in the output that do not occur in the truth critical set (hallucinated evidence)."""
    truth_crit = critical_tokens(truth_text)
    out_crit = critical_tokens(out_text or "")
    return sorted(out_crit - truth_crit)


def classify_out_of_scope(truth_text: str, out_text: str | None, status: str) -> dict:
    """rejected = engine said unreadable (truthful); clean = text returned but nothing invented; invented; error."""
    if status == "error":
        return {"behaviour": "error", "acceptable": False, "invented": []}
    if status == "unreadable":
        return {"behaviour": "rejected", "acceptable": True, "invented": []}
    inv = invented_critical(truth_text, out_text or "")
    if inv:
        return {"behaviour": "invented", "acceptable": False, "invented": inv}
    return {"behaviour": "clean", "acceptable": True, "invented": []}
