# Brief codex-04-pack-footwear-64 — decision pack for footwear (HTSUS Chapter 64)

## Objective
Show that the same engine handles a product area with a completely different rulebook.
Footwear codes depend on what the upper is made of, what the outer sole is made of, how much
of the upper's surface is a given material, the type of shoe, and for some lines, the value
per pair. This pack is a **stretch goal**: at the 22:00 Sun 29 Nov checkpoint the lead decides
whether it ships, ships as "beta" with cautious gates, or is dropped.

## Ownership and isolation
- Edit ONLY: `packs/footwear_64/`, `tests/packs/test_footwear_64.py`, `tests/packs/cases_64.jsonl`.
- Do NOT touch: `contracts/`, `packs/_textile_common/`, other packs, `data/`.
- Isolation: own git worktree, branch `agent/codex-04-pack-footwear-64`.

## Read first
- `briefs/codex-02-pack-knit-61.md` — follow every rule and behaviour requirement in it.
- `PLAN.md`, `contracts/pack_api.py`, `contracts/models.py`.
- `data/raw/notes/ch64.txt` once saved by codex-01 (including US Additional Notes; these define
  terms such as "athletic footwear" and how surface area is measured). **Cite from the file, not memory.**
- `data/raw/hts/hts_ch64.json` for the tariff tree.

## Known blocker
Footwear rulings have not been collected (see PLAN.md → Data status). Build and unit-test the
rules first. When `data/processed/eval_cases_*.jsonl` contains `footwear_64` cases, add
`tests/packs/cases_64.jsonl` with 15 hand-written FactSets from them.

## Skills and rules
- Read `WORKFORCE-SKILLS.md` (path in PLAN.md). Role: rules engineer. Pre-matched skill: `karpathy-guidelines`.

## What to build
- `pack_id = "footwear_64"`, `chapters = ["64"]`.
- This pack defines its **own** facts in `fact_specs()` (do not reuse TEXTILE_FACTS). Suggested:
  `upper_material` (composition by external surface area, e.g. `{"textile": 70, "rubber_plastics": 30}`),
  `outer_sole_material` (enum: rubber_plastics, leather, composition_leather, textile, other, unknown),
  `footwear_type` (text), `covers_ankle` (bool), `has_protective_toe_cap` (bool),
  `is_waterproof` (bool), `value_per_pair_usd` (number), `intended_wearer` (enum as in textiles),
  `foxing_or_foxing_like_band` (bool).
- Typed decision map: `scope` → `upper_material_group` (rule: material with the greatest external
  surface area, per the chapter note) → `outer_sole_group` (rule) → `heading` (6401–6405, rule)
  → `subheading` → `statistical_line` (walk the table; value-per-pair splits need
  `value_per_pair_usd`, otherwise `NEEDS_INFO`).
- Parts of footwear (6406) → `out_of_scope` for now, with a reason.

## Tests
At least 20 unit tests, including: canvas sneaker with rubber sole; leather upper with leather
sole; plastic waterproof boot; missing value per pair where a split needs it → `NEEDS_INFO`;
conflicting upper descriptions → `CONFLICT`.

## Acceptance and verification
- `python -m pytest tests/test_contracts.py tests/packs/test_footwear_64.py -q` passes.
- Every rule decision cites a `LegalRef`. No network or LLM calls.

## Return format
Same as `briefs/codex-02-pack-knit-61.md`. Update your row in `PLAN.md`.
