# Brief codex-02-pack-knit-61 — decision pack for knitted clothing (HTSUS Chapter 61)

## Objective
Write the pack that turns extracted facts about a knitted garment into a 10-digit US tariff
code, one typed decision at a time, each with its reasons, confidence and legal citation.
This is the core of the demo, so correctness and honest refusal matter more than coverage.

## Ownership and isolation
- Edit ONLY: `packs/apparel_knit_61/`, `tests/packs/test_apparel_knit_61.py`, `tests/packs/cases_61.jsonl`.
- Read but do NOT edit: `packs/_textile_common/` (shared rules owned by the lead), `contracts/`, `data/`.
- Isolation: own git worktree, branch `agent/codex-02-pack-knit-61`.

## Read first
- `PLAN.md`.
- `contracts/pack_api.py` — the `Pack` protocol and the six hard rules at the top. Follow them exactly.
- `contracts/models.py` — `FactSpec`, `FactSet`, `DecisionNodeSpec`, `DecisionResult`,
  `DecisionStatus`, `LegalRef`, `Method`, and `TEXTILE_FACTS` at the bottom.
- `contracts/fixtures/example_classification_result.json` — the shape of a finished result
  (men's cotton T-shirt → `6109.10.0012`).
- `packs/_textile_common/rules.py` — use `chief_fibre()` and `wearer_rule()`; do not reimplement them.
- `data/raw/notes/ch61.txt` and `data/raw/notes/section_xi.txt` once codex-01 has saved them.
  **Cite legal text from these files, never from memory.** Until they exist, write the rule and
  mark the `LegalRef.excerpt` as `"TODO: verify against data/raw/notes"`.
- `data/hts_table.py` (from codex-01) for `get`, `children`, `effective_rate`, `lineage`.
  Until it exists, read `data/raw/hts/hts_ch61.json` directly in tests.

## Skills and rules
- Read `WORKFORCE-SKILLS.md` (path in PLAN.md). Role: rules engineer.
  Pre-matched skill: `karpathy-guidelines`. Report any tool gap.

## What to build
`packs/apparel_knit_61/__init__.py` exposes `PACK`, an object implementing `Pack` with
`pack_id = "apparel_knit_61"` and `chapters = ["61"]`.

Suggested decision map (refine it from the legal notes; keep every node small and typed):

| node_id | Question | Answers | Method |
|---|---|---|---|
| `scope` | Is this a knitted or crocheted garment or clothing accessory? | `in_scope`, `out_of_scope` | rule |
| `garment_heading` | Which heading (6101–6117)? | `"6101"` … `"6117"` | rule (a saved scoring model may break ties; it must be deterministic) |
| `wearer` | Men's/boys', women's/girls', or babies'? | `men_or_boys`, `women_or_girls`, `babies` | rule via `wearer_rule()` |
| `fibre` | Which fibre group decides the subheading? | `cotton`, `wool`, `man_made`, `silk`, `other` | rule via `chief_fibre()` |
| `subheading` | Which 6- and 8-digit subheading? | codes from the table | rule (walk the table tree) |
| `statistical_line` | Which 10-digit line? | codes from the table | rule (walk the table tree using `lineage()`) |

Behaviour requirements:
- **Never guess a missing fact.** If a line depends on a fact you do not have (for example
  "all white", "thermal", "underwear", a weight threshold, "containing 23% or more by weight of wool"),
  return `NEEDS_INFO`, list the fact you need, and put your best guesses in `alternatives`.
  Do not fall back to "Other" unless the facts clearly rule out the named lines.
- If `FactSet.conflicts` touches a fact you use, return `CONFLICT`.
- Woven garments return `out_of_scope` with the reason "woven: belongs to Chapter 62".
- `final_code()` must return a code that exists in the table as a 10-digit line.
- Priority of depth: headings **6105, 6106, 6109, 6110** to the full 10 digits first; then
  6101–6104, 6107, 6108, 6111–6117 to at least 6 digits, and 10 digits where time allows.
  Sets, suits and ensembles (Chapter 61 notes) may return `NEEDS_BROKER_REVIEW`-worthy low confidence
  with a clear reason rather than a forced answer.

## Tests
`tests/packs/test_apparel_knit_61.py`, at least 30 tests, including:
- the fixture case: men's 100% cotton crew-neck tee → `6109.10.0012`;
- unisex hoodie with no front closure → women's (legal default), with the note cited;
- 60% cotton / 40% polyester sweatshirt → cotton; 50% cotton / 50% polyester → man-made
  (heading that occurs last in numerical order);
- missing fibre percentages → `NEEDS_INFO` naming `fibre_composition`;
- "woven polo" → `out_of_scope` (or `CONFLICT` if facts say knit and woven);
- babies' garment by size range → babies' heading.
Also `tests/packs/cases_61.jsonl`: 20 real dev rulings from `data/processed/eval_cases_dev.jsonl`
where you hand-write the facts (as a FactSet) from the ruling's description and check the pack
reaches the ruling's code. Report how many match.

## Acceptance and verification
- `python -m pytest tests/test_contracts.py tests/packs/test_apparel_knit_61.py -q` passes.
- Every `DecisionResult` with `method == "rule"` has at least one `LegalRef`.
- No network or LLM calls anywhere in the pack.

## Return format (keep it short)
1. Status: done | partial | blocked
2. Files changed: path — one-line summary
3. Contract deltas: any change others must know about, or "none"
4. Verification: command + pass/fail; hand-written ruling cases matched X of 20
5. Headings covered to 10 digits / to 6 digits
6. Risks / blockers: one line or "none"

Update your row in `PLAN.md` → Status when you start and finish.
