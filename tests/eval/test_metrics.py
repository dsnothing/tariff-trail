import pytest

from contracts.models import EvalCase, EvalPrediction, Gate
from eval.metrics import build_report, duty_error_usd, score_prediction


def case(id="a", code="6109.10.0012"):
    return EvalCase(case_id=id, source="synthetic", split="dev", pack_id="apparel_knit_61",
                    input_text="Unrelated supplier description", expected_hts=code)


def pred(id="a", code="6109.10.0012", gate=Gate.READY_FOR_APPROVAL, confidence=.9, system="tariff_trail"):
    return EvalPrediction(case_id=id, system=system, predicted_hts=code, gate=gate, confidence=confidence)


def test_hand_computed_metrics():
    cases = [case(str(i)) for i in range(4)]
    predictions = [pred("0"), pred("1", "6109.10.0099", confidence=.8),
                   pred("2", "6109.90.0012", confidence=.6),
                   pred("3", gate=Gate.NEEDS_BROKER_REVIEW, confidence=.4)]
    report = build_report(cases, predictions, run_id="manual", system="tariff_trail")
    assert report.accuracy_4 == .75
    assert report.accuracy_6 == .5
    assert report.accuracy_10 == .25
    assert report.abstain_rate == .25
    assert report.accuracy_when_ready == pytest.approx(1/3)


@pytest.mark.parametrize("confidence,index", [(0,0),(.4999,0),(.5,1),(.7,2),(.85,3),(.95,4),(1,4)])
def test_calibration_boundaries(confidence, index):
    report = build_report([case()], [pred(confidence=confidence)], run_id="bands", system="tariff_trail")
    assert sum(b['n'] for b in report.calibration_buckets) == 1
    assert report.calibration_buckets[index]['n'] == 1
    assert report.calibration_buckets[index]['accuracy'] == 1


@pytest.mark.parametrize("confidence,ready", [(.8499,False),(.85,True),(1,True),(None,False)])
def test_baseline_ready_threshold(confidence, ready):
    p = score_prediction(case(), pred(confidence=confidence, system="plain_llm_baseline"))
    assert (p.gate == Gate.READY_FOR_APPROVAL) == ready
    assert p.correct_10 == ready


def test_nulls_and_empty_population():
    report = build_report([], [], run_id="empty", system="tariff_trail")
    assert report.accuracy_when_ready is None
    assert report.n_cases == 0
    p = score_prediction(case(code=None), pred(code=None, gate=Gate.NEEDS_SUPPLIER_INFO))
    assert p.correct_10 is False
    report = build_report([case()], [pred(gate=Gate.NEEDS_SUPPLIER_INFO, confidence=None)], run_id="hold", system="tariff_trail")
    assert report.abstain_rate == 1
    assert report.accuracy_when_ready is None
    assert sum(b['n'] for b in report.calibration_buckets) == 0


def test_normalized_prefixes():
    assert score_prediction(case(), pred(code="6109.10.00.12")).correct_10
    assert not score_prediction(case(), pred(code="6109.10")).correct_10
    assert not score_prediction(case(), pred(code=None)).correct_4


@pytest.mark.parametrize("confidence", [-.1, 1.1, float('nan'), float('inf')])
def test_invalid_confidence(confidence):
    with pytest.raises(ValueError):
        score_prediction(case(), pred(confidence=confidence))


def test_invalid_population():
    for cases, predictions in [([case(),case()], [pred(),pred()]),
                               ([case()], []), ([case()], [pred('other')]),
                               ([case()], [pred(system='plain_llm_baseline')])]:
        with pytest.raises(ValueError):
            build_report(cases, predictions, run_id="bad", system="tariff_trail")


def test_duty_error_requires_reference_and_value():
    assert duty_error_usd(12, 10, 100) == 2
    assert duty_error_usd(0, 0, 0) == 0
    for args in [(None,10,100),(12,None,100),(12,10,None)]:
        assert duty_error_usd(*args) is None
    with pytest.raises(ValueError):
        duty_error_usd(12, 10, -1)
