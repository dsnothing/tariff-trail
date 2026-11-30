"""Unit tests for the locked OCR-10 metric functions only (hand-made strings; no engine, no data files)."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ocrbench_metrics as M


def test_normalisation_keeps_numbers_and_strips_edges():
    assert M.tokens("(65%) Polyester, 35% Cotton.") == ["65%", "polyester", "35%", "cotton"]
    assert M.tokens("Weight: 4.5 kg; HS 6110.20, ST-4471.") == ["weight", "4.5", "kg", "hs", "6110.20", "st-4471"]
    assert M.tokens("1,200 pcs — “ok”") == ["1,200", "pcs", "ok"]
    assert M.tokens("ﬁne 180g/m²") == ["fine", "180g/m2"]  # NFKC: ligature + superscript two
    assert M.tokens("• - ... —") == []
    assert M.tokens("$12.50") == ["12.50"]


def test_critical_tokens():
    c = M.critical_tokens("65% Polyester 35% Cotton, 180 gsm, ST-4471 and HS 6110.20 on 150 cm width")
    assert c == {"65%", "35%", "polyester", "cotton", "180", "gsm", "st-4471", "6110.20", "150", "cm"}
    # a unit is critical only when it follows a number; plain words are not critical
    assert "kg" not in M.critical_tokens("the kg unit is metric")
    assert "kg" in M.critical_tokens("net 12.5 kg")
    assert "wool" in M.critical_tokens("pure wool blend")
    assert M.critical_tokens("hello world") == set()


def test_bag_f1_order_insensitive_and_multiset():
    assert M.bag_f1(["a", "b", "c", "d"], ["d", "c", "b", "a"])[0] == 1.0
    f1, p, r = M.bag_f1(["a", "a", "b"], ["a", "b", "b"])
    assert math.isclose(p, 2 / 3) and math.isclose(r, 2 / 3) and math.isclose(f1, 2 / 3)
    assert M.bag_f1([], [])[0] == 1.0
    assert M.bag_f1(["a"], [])[0] == 0.0
    assert M.bag_f1([], ["a"])[0] == 0.0


def _words(n):
    return ["".join(chr(97 + (i // 26 ** k) % 26) for k in range(3)) for i in range(n)]  # n distinct letter-only words


def test_judge_pass_and_each_failure_mode():
    base = _words(100)
    truth = " ".join(base) + " 65% Polyester 180 gsm"  # 104 tokens, 4 critical
    assert M.judge(truth, truth, "ok")["passed"]
    # unreadable / error always fail, even if the text would match
    assert not M.judge(truth, truth, "unreadable")["passed"]
    assert not M.judge(truth, truth, "error")["passed"]
    assert M.judge(truth, truth, "unreadable")["not_rejected"] is False
    # one wrong critical token fails although F1 stays high
    j = M.judge(truth, truth.replace("65%", "55%"), "ok")
    assert j["f1_ok"] and not j["critical_ok"] and not j["passed"] and j["critical_missing"] == ["65%"]
    # many wrong plain words fail F1 although every critical token is present
    degraded = " ".join(["zzzq"] * 12 + base[12:]) + " 65% Polyester 180 gsm"
    j2 = M.judge(truth, degraded, "ok")
    assert j2["critical_ok"] and not j2["f1_ok"] and not j2["passed"]


def test_f1_threshold_is_inclusive():
    # 100 truth tokens, output has 100 tokens with exactly 5 wrong: tp=95 -> F1 = 0.95 exactly -> pass
    base = _words(100)
    out = ["zzzq"] * 5 + base[5:]
    j = M.judge(" ".join(base), " ".join(out), "ok")
    assert j["f1"] == 0.95 and j["f1_ok"] and j["passed"]
    # 6 wrong -> 0.94 -> fail
    out6 = ["zzzq"] * 6 + base[6:]
    assert not M.judge(" ".join(base), " ".join(out6), "ok")["f1_ok"]


def test_case_and_edge_punctuation_do_not_matter():
    j = M.judge("Cotton 100%", "COTTON, 100%.", "ok")
    assert j["f1"] == 1.0 and j["passed"]


def test_critical_token_must_be_whole_token_not_substring():
    j = M.judge("net 180 gsm", "net 1180 gsm", "ok")
    assert not j["critical_ok"] and j["critical_missing"] == ["180"]
    j = M.judge("ST-4471", "ST 4471", "ok")
    assert not j["critical_ok"]


def test_cer():
    assert M.cer("abc", "abc") == 0.0
    assert math.isclose(M.cer("abcd", "abxd"), 0.25)
    assert M.cer("", "x") is None
    assert math.isclose(M.cer("Hello  World", "hello world"), 0.0)  # whitespace + case normalised


def test_wilson_interval():
    lo, hi = M.wilson(95, 100)
    assert 0.88 < lo < 0.90 and 0.97 < hi < 0.99
    assert M.wilson(0, 0) == (0.0, 0.0)
    lo, hi = M.wilson(140, 140)
    assert hi == 1.0 or math.isclose(hi, 1.0)
    assert 0.97 < lo < 0.98


def test_percentile():
    assert M.percentile([1, 2, 3, 4, 5], 0.5) == 3
    assert M.percentile([1, 2], 0.95) == 1.95
    assert M.percentile([], 0.5) is None


def test_out_of_scope_classification():
    truth = "Style ST-4471 65% cotton 35% poly"
    assert M.classify_out_of_scope(truth, None, "unreadable")["behaviour"] == "rejected"
    assert M.classify_out_of_scope(truth, None, "error")["behaviour"] == "error"
    assert M.classify_out_of_scope(truth, "", "ok")["behaviour"] == "clean"
    assert M.classify_out_of_scope(truth, "style st-4471 65% cotton", "ok")["behaviour"] == "clean"
    r = M.classify_out_of_scope(truth, "Style ST-4471 55% cotton 45% poly", "ok")
    assert r["behaviour"] == "invented" and set(r["invented"]) == {"55%", "45%"} and not r["acceptable"]
    # blank page: any critical-looking token is invented
    assert M.classify_out_of_scope("", "100% cotton", "ok")["behaviour"] == "invented"
    assert M.classify_out_of_scope("", "", "ok")["behaviour"] == "clean"
