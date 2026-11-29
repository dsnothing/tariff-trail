# Brief codex-03-pack-woven-62 — decision pack for woven clothing (HTSUS Chapter 62)

## Objective
Same job as the knit pack, for woven (not knitted) clothing: shirts, blouses, trousers,
dresses, suits, coats, underwear, accessories. Correctness and honest refusal matter more
than coverage.

## Ownership and isolation
- Edit ONLY: `packs/apparel_woven_62/`, `tests/packs/test_apparel_woven_62.py`, `tests/packs/cases_62.jsonl`.
- Read but do NOT edit: `packs/_textile_common/`, `packs/apparel_knit_61/`, `contracts/`, `data/`.
- Isolation: own git worktree, branch `agent/codex-03-pack-woven-62`.

## Read first
- `briefs/codex-02-pack-knit-61.md` — **follow every rule and behaviour requirement in it**;
  this brief only lists the differences.
- `PLAN.md`, `contracts/pack_api.py`, `contracts/models.py`, `packs/_textile_common/rules.py`.
- `data/raw/notes/ch62.txt` and `data/raw/notes/section_xi.txt` once saved by codex-01.

## Skills and rules
- Read `WORKFORCE-SKILLS.md` (path in PLAN.md). Role: rules engineer.
  Pre-matched skill: `karpathy-guidelines`.

## Differences from the knit pack
- `pack_id = "apparel_woven_62"`, `chapters = ["62"]`, headings 6201–6217.
- `scope`: woven → in scope; knit → `out_of_scope` with "knit: belongs to Chapter 61";
  nonwoven or coated/laminated fabric → low confidence with the reason, because some of
  those garments belong to heading 6210 or to other chapters.
- Priority of depth: **6203, 6204, 6205, 6206** (trousers, dresses/skirts, men's shirts,
  women's blouses) to the full 10 digits first; then 6201, 6202, 6211, 6212, then the rest
  to at least 6 digits.
- Watch for facts that only woven lines use (for example "corduroy", "denim", "containing 36% or
  more by weight of flax"). Missing → `NEEDS_INFO`, never a silent "Other".

## Tests
`tests/packs/test_apparel_woven_62.py`, at least 30 tests, including:
- men's 100% cotton woven dress shirt with left-over-right buttons → heading 6205, cotton;
- women's blouse, right-over-left, 100% polyester → 6206, man-made;
- blue cotton denim trousers, men's → the denim line in 6203;
- shirt with no closure information and no stated wearer → women's (legal default), note cited;
- knit fabric → `out_of_scope`.
Plus `tests/packs/cases_62.jsonl` with 20 hand-written FactSets from real dev rulings.

## Acceptance and verification
- `python -m pytest tests/test_contracts.py tests/packs/test_apparel_woven_62.py -q` passes.
- Every rule decision cites a `LegalRef`. No network or LLM calls.

## Return format
Same as `briefs/codex-02-pack-knit-61.md`. Update your row in `PLAN.md`.
