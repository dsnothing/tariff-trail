"""Shared textile rules used by the Chapter 61 and 62 packs. Owned by the lead.

Two rules live here so both clothing packs apply them identically:

1. chief_fibre(): which fibre decides the subheading when a garment mixes fibres.
   Based on HTSUS Section XI, Note 2 and Subheading Note 2(A):
   - goods of mixed fibres are classified as if made wholly of the fibre that
     predominates by weight over each other single fibre;
   - when none predominates, use the fibre whose heading occurs last in
     numerical order among those that equally merit consideration;
   - when man-made filaments (Chapter 54) and man-made staple fibres
     (Chapter 55) are both involved with another chapter, Chapters 54 and 55
     are treated as a single chapter, so synthetic and artificial fibres are
     added together before comparing with e.g. cotton.
   VERIFY these sentences against data/raw/notes/section_xi.txt once codex-01
   saves it, and replace LEGAL_EXCERPT_* with the exact wording.

2. wearer_rule(): men's/boys' vs women's/girls' vs babies', based on the
   Chapter 61 and 62 notes: left-over-right front closure is men's,
   right-over-left is women's, unless the cut clearly shows otherwise; a
   garment that cannot be identified as either is classified as women's.
   Babies' garments are those for young children of a body height not
   exceeding 86 cm (VERIFY against the chapter notes).
"""

from __future__ import annotations

from dataclasses import dataclass, field

# Fibre names as suppliers write them -> fibre group.
FIBRE_GROUP: dict[str, str] = {
    "silk": "silk",
    "wool": "wool", "merino": "wool", "cashmere": "wool", "alpaca": "wool", "mohair": "wool",
    "angora": "wool", "camel hair": "wool", "yak": "wool", "fine animal hair": "wool",
    "cotton": "cotton", "organic cotton": "cotton", "pima cotton": "cotton",
    "linen": "other_vegetable", "flax": "other_vegetable", "ramie": "other_vegetable",
    "hemp": "other_vegetable", "jute": "other_vegetable",
    "polyester": "synthetic", "recycled polyester": "synthetic", "nylon": "synthetic",
    "polyamide": "synthetic", "acrylic": "synthetic", "modacrylic": "synthetic",
    "polypropylene": "synthetic", "elastane": "synthetic", "spandex": "synthetic", "lycra": "synthetic",
    "rayon": "artificial", "viscose": "artificial", "modal": "artificial", "lyocell": "artificial",
    "tencel": "artificial", "acetate": "artificial", "triacetate": "artificial", "cupro": "artificial",
    "bamboo viscose": "artificial", "bamboo rayon": "artificial",
}

# HTSUS chapter for each group; used for the "last in numerical order" tie-break.
GROUP_CHAPTER: dict[str, int] = {
    "silk": 50, "wool": 51, "cotton": 52, "other_vegetable": 53, "synthetic": 54, "artificial": 54,
}

# Output groups the packs branch on. Synthetic + artificial are reported together
# as "man_made" because Chapters 54 and 55 are treated as one when compared with others.
OUTPUT_GROUP = {
    "silk": "silk", "wool": "wool", "cotton": "cotton", "other_vegetable": "other_vegetable",
    "synthetic": "man_made", "artificial": "man_made",
}

LEGAL_EXCERPT_FIBRE = (
    "TODO: verify against data/raw/notes/section_xi.txt - Section XI Note 2(A): classify as if "
    "consisting wholly of the textile material which predominates by weight over each other single "
    "textile material; when none predominates, the one which occurs last in numerical order among "
    "those which equally merit consideration. Note 2(B)(c): when both Chapters 54 and 55 are "
    "involved with any other chapter, Chapters 54 and 55 are treated as a single chapter."
)
LEGAL_EXCERPT_WEARER = (
    "TODO: verify against data/raw/notes/ch61.txt and ch62.txt - Garments designed for left over "
    "right closure at the front shall be regarded as men's or boys' garments, and those designed "
    "for right over left closure at the front as women's or girls' garments. These provisions do "
    "not apply where the cut of the garment clearly indicates that it is designed for one or other "
    "of the sexes. Garments which cannot be identified as either men's or boys' garments or as "
    "women's or girls' garments are to be classified in the headings covering women's or girls' garments."
)


@dataclass
class FibreOutcome:
    group: str | None  # cotton | wool | man_made | silk | other_vegetable | None if undecidable
    shares: dict[str, float] = field(default_factory=dict)  # output group -> percent
    reasons: list[str] = field(default_factory=list)
    unknown_fibres: list[str] = field(default_factory=list)
    tie_broken: bool = False
    total_pct: float = 0.0


def chief_fibre(composition: dict[str, float] | None) -> FibreOutcome:
    """Decide the fibre that governs classification.

    Returns group=None (never a guess) when composition is missing, sums far from
    100%, or contains fibres we cannot place.
    """
    if not composition:
        return FibreOutcome(group=None, reasons=["No fibre percentages were given."])

    shares: dict[str, float] = {}
    unknown: list[str] = []
    for raw_name, pct in composition.items():
        name = raw_name.strip().lower()
        grp = FIBRE_GROUP.get(name)
        if grp is None:
            unknown.append(raw_name)
            continue
        out = OUTPUT_GROUP[grp]
        shares[out] = shares.get(out, 0.0) + float(pct)

    total = sum(float(p) for p in composition.values())
    outcome = FibreOutcome(group=None, shares=shares, unknown_fibres=unknown, total_pct=total)

    if unknown:
        outcome.reasons.append(f"Unrecognised fibre name(s): {', '.join(unknown)}. A person must check.")
        return outcome
    if abs(total - 100.0) > 2.0:
        outcome.reasons.append(f"Fibre percentages add up to {total:g}%, not 100%. A person must check.")
        return outcome

    top = max(shares.values())
    leaders = [g for g, v in shares.items() if abs(v - top) < 1e-9]
    if len(leaders) == 1:
        outcome.group = leaders[0]
        outcome.reasons.append(f"{leaders[0].replace('_', '-')} is the largest share by weight ({top:g}%).")
        return outcome

    def chapter(g: str) -> int:
        return max(GROUP_CHAPTER[k] for k, v in OUTPUT_GROUP.items() if v == g)

    winner = max(leaders, key=chapter)
    outcome.group = winner
    outcome.tie_broken = True
    outcome.reasons.append(
        f"No single fibre predominates ({', '.join(leaders)} tie at {top:g}%). "
        f"Using the one that comes last in numerical order: {winner.replace('_', '-')}."
    )
    return outcome


@dataclass
class WearerOutcome:
    answer: str  # men_or_boys | women_or_girls | babies
    confidence: float
    reasons: list[str]
    conflict: bool = False


def wearer_rule(
    intended_wearer: str | None,
    front_closure: str | None,
    is_babies_size: bool | None = None,
) -> WearerOutcome:
    """Apply the men's/women's/babies' rule.

    intended_wearer: men | women | boys | girls | infant | unisex | unknown | None
    front_closure:   left_over_right | right_over_left | none | zip_centre | unknown | None
    is_babies_size:  True when the size range is for babies (pack decides from size facts)
    """
    if is_babies_size or intended_wearer == "infant":
        return WearerOutcome("babies", 0.85, ["Sized for babies, so the babies' garments heading applies."])

    stated = {"men": "men_or_boys", "boys": "men_or_boys", "women": "women_or_girls", "girls": "women_or_girls"}.get(
        intended_wearer or ""
    )
    by_closure = {"left_over_right": "men_or_boys", "right_over_left": "women_or_girls"}.get(front_closure or "")

    if by_closure and stated and by_closure != stated:
        return WearerOutcome(
            by_closure,
            0.5,
            [
                f"Supplier says {intended_wearer}, but the front closes "
                f"{front_closure.replace('_', ' ')}, which the legal note treats as "
                f"{'men' if by_closure == 'men_or_boys' else 'women'}'s. A person must decide "
                "whether the cut clearly shows otherwise."
            ],
            conflict=True,
        )
    if by_closure:
        return WearerOutcome(by_closure, 0.95, [f"Front closes {front_closure.replace('_', ' ')}."])
    if stated:
        return WearerOutcome(stated, 0.85, [f"No left/right closure; supplier states {intended_wearer}'s."])
    return WearerOutcome(
        "women_or_girls",
        0.8,
        [
            "Cannot be identified as men's or women's (no left/right closure, no stated wearer). "
            "The legal note says such garments are classified as women's or girls'."
        ],
    )
