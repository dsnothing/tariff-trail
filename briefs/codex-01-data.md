# Brief codex-01-data — tariff table loader, ruling parser, evaluation cases, legal notes

## Objective
Turn the raw downloads into clean, trustworthy inputs for everyone else: a
tariff-table object the packs can query, a set of evaluation cases built from
real CBP rulings with the answers removed, and the legal notes as text files.

## Ownership and isolation
- Edit ONLY: `data/` and `tests/data/`.
- Do NOT touch: `contracts/`, `engine/`, `packs/`, `eval/`, `web/`, `PLAN.md` (except your status row).
- Isolation: own git worktree, branch `agent/codex-01-data`.

## Read first
- `PLAN.md` (whole file; short).
- `contracts/models.py` — especially `EvalCase`, `Gate`.
- `contracts/pack_api.py` — the `TariffTable` and `TariffRow` protocols you implement.
- `contracts/__init__.py` — `normalize_hts()`; use it for every code you store.
- `data/raw/hts/hts_ch61.json` — look at rows around `6109.10.00`: 10-digit lines are
  written `6109.10.00.12`; rows with an empty `htsno` are group headers like
  `"Men's or boys':"` and must be kept, because they give meaning to the lines below them.
- `data/raw/cross/N350000.json`-style files once downloaded: each is `{"text": ..., ...}`. Inspect the real keys before parsing.

## Skills and rules
- Read `C:\Users\ds980_ugnlatu\OneDrive\Documents\ChatGPT\Skills & Efficiency\WORKFORCE-SKILLS.md`.
- Role: data engineer. Pre-matched skills: `karpathy-guidelines`, `analyze-data-quality`
  (paths: `C:\Users\ds980_ugnlatu\.agents\skills\<name>\SKILL.md`). Report any tool gap.
- Never call the CROSS search API and never guess ruling numbers (see PLAN.md rule 5).
  `data/scripts/fetch_rulings.py` may already be running; do not start a second copy.
  It resumes safely, so if it stopped early you may rerun it once.

## Tasks, in priority order

### 1. Tariff table loader — `data/hts_table.py` (needed first; packs depend on it)
- `load_table(chapters: Iterable[str] = ("61", "62", "64")) -> HtsTable`.
- `HtsTable` implements the `TariffTable` protocol from `contracts/pack_api.py`:
  `edition`, `get()`, `children()`, `effective_rate()`.
- Also add `lineage(htsno) -> list[str]`: the descriptions of every ancestor row,
  **including unnumbered group headers**, from the heading down to the line itself.
  Example: `lineage("6109.10.0012")` →
  `["T-shirts, singlets, tank tops ...", "Of cotton", "Men's or boys':", "Other T-shirts:", "Men's (338)"]`.
- Parent/child structure comes from the `indent` field and row order.
- `effective_rate()` returns the `general` text from the nearest ancestor that has one
  (for `6109.10.0012` that is `"16.5%"` from `6109.10.00`).
- Store codes in canonical form with `normalize_hts()`. Keep header rows with `htsno=""`
  and give them a stable internal id.
- `edition` = `"HTSUS export <download date> (hts.usitc.gov)"`; read the date from the file's modified time.

### 2. Legal notes — `data/raw/notes/`
- Find the **current** edition text of: Section XI notes (including Subheading Notes),
  Chapter 61 notes, Chapter 62 notes, Chapter 64 notes, the General Rules of
  Interpretation (GRI), and any US Additional Notes for those chapters, on `hts.usitc.gov`
  or `usitc.gov`. Save each as plain text: `section_xi.txt`, `ch61.txt`, `ch62.txt`,
  `ch64.txt`, `gri.txt`. Put the source URL, edition and retrieval date on the first lines.
- If only an older edition is available, use the newest you can find and say so in the header.
- Optional, if quick: CBP Informed Compliance Publications on apparel terminology and on footwear
  (cbp.gov), saved the same way.

### 3. Ruling parser — `data/scripts/parse_rulings.py` → `data/processed/rulings.jsonl`
One record per ruling with: `ruling_no`, `date` (ISO), `category`, `tariff_numbers`
(canonical), `subject` (the "Re:" line), `facts_text` (the product description part only),
`multi_item` (true if the ruling classifies more than one style/product), `sha256` of the
raw text.
- New York rulings (`N…`) usually go: letter header → description of the merchandise →
  "The applicable subheading for … will be …" → duty rate → closing.
  Headquarters rulings (`H…`) have FACTS / ISSUE / LAW AND ANALYSIS / HOLDING sections;
  use FACTS only.

### 4. Answer removal and leakage check
`facts_text` must not reveal the answer. Remove:
- everything from the first sentence containing "applicable subheading", "is classified",
  "classification of the", "HOLDING" or "LAW AND ANALYSIS" onward;
- every HTS-looking number (`\b\d{4}(\.\d{2}){1,3}\b`, `\b\d{4}\.\d{2}\.\d{4}\b`, "heading 6109", "subheading …");
- duty rates ("… percent ad valorem");
- the addressee name and address block, and any "Dear …" line.
Then **check**: write `tests/data/test_leakage.py` that fails if any processed `facts_text`
contains a 4-digit heading number from 50–65 in an HTS-like pattern, or the words
"subheading", "heading", "classified", "HTSUS". Drop (and count) records that cannot be cleaned.

### 5. Evaluation cases — `data/scripts/build_eval_cases.py`
→ `data/processed/eval_cases_dev.jsonl` and `data/processed/eval_cases_test.jsonl`, each line an
`EvalCase` (validate with Pydantic).
- Keep only single-item classification rulings whose code is a 10-digit line that **exists in the
  current tariff table** (codes change over the years; count what you drop and why).
- `split = "test"` if the ruling date is on or after 2025-01-01, else `"dev"`.
- `pack_id`: `apparel_knit_61` for codes starting 61, `apparel_woven_62` for 62, `footwear_64` for 64.
- `source = "cbp_ruling"`, `input_text = facts_text`, `expected_hts` canonical.

### 6. Report — `data/REPORT.md`
Plain-language counts: rulings downloaded, parsed, dropped (by reason), multi-item, dev/test
sizes per pack, date range, and 5 random examples of `input_text` so a human can spot-check that no
answers leak.

## Acceptance and verification
- `python -m pytest tests/test_contracts.py tests/data -q` passes.
- Tests in `tests/data/test_hts_table.py` cover at least: `effective_rate("6109.10.0012") == "16.5%"`;
  `lineage("6109.10.0012")` contains `"Other T-shirts:"`; `children("6109.10")` returns the
  10-digit lines; unknown code returns `None`.
- Leakage test passes on the full processed set.

## Return format (keep it short)
1. Status: done | partial | blocked
2. Files changed: path — one-line summary
3. Contract deltas: any change others must know about, or "none"
4. Verification: command + pass/fail
5. Counts: dev/test cases per pack
6. Risks / blockers: one line or "none"

Update your row in `PLAN.md` → Status when you start and finish.
