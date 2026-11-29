from packs._textile_common.rules import chief_fibre, wearer_rule


def test_single_fibre():
    assert chief_fibre({"cotton": 100}).group == "cotton"


def test_majority_wins():
    assert chief_fibre({"cotton": 60, "polyester": 40}).group == "cotton"


def test_tie_goes_to_last_numerical_order():
    out = chief_fibre({"cotton": 50, "polyester": 50})
    assert out.group == "man_made" and out.tie_broken


def test_man_made_fibres_are_added_together():
    # 40 cotton vs 35 polyester + 25 rayon = 60 man-made
    assert chief_fibre({"cotton": 40, "polyester": 35, "rayon": 25}).group == "man_made"


def test_missing_or_bad_composition_never_guesses():
    assert chief_fibre(None).group is None
    assert chief_fibre({"cotton": 60, "polyester": 20}).group is None  # sums to 80
    assert chief_fibre({"cotton": 50, "mystery fibre": 50}).group is None


def test_closure_rules():
    assert wearer_rule(None, "left_over_right").answer == "men_or_boys"
    assert wearer_rule(None, "right_over_left").answer == "women_or_girls"


def test_unidentifiable_defaults_to_womens():
    out = wearer_rule("unisex", "none")
    assert out.answer == "women_or_girls" and "women's" in out.reasons[0]


def test_conflict_is_flagged():
    out = wearer_rule("women", "left_over_right")
    assert out.conflict and out.confidence < 0.6


def test_babies():
    assert wearer_rule("infant", None).answer == "babies"
    assert wearer_rule("unisex", "none", is_babies_size=True).answer == "babies"
