# Claude checkpoint review — Tariff Trail 975bb56 (code 07d2543)

- Reviewer: Claude Opus 5.5, independent L6 lead review, requested by the parent T3 thread after the 2026-11-29 04:10 Toronto cutoff (09:10 UTC).
- Skills: ponytail-review and karpathy-guidelines, both read in full. claude-api was used only to check the Anthropic request headers.
- Capability gaps: no live LLM calls, no access to held-out data, and read-only on the repository except for this file.
- Scope: I read the source itself, not only the summaries: engine/{extractor,pipeline,llm}.py, api/{main,store}.py, contracts/{models,pack_api}.py, data/hts_table.py, eval/{run_eval,metrics}.py, packs/apparel_knit_61/legal.py, tests/integration/test_workflow.py, plus web/src api/client.ts, lib/labels.ts and mocks/mockStore.ts.
- Reproductions: I ran scratch scripts outside the repository against temporary SQLite databases with a fake LLM and no network. No repository files were changed, apart from adding this report.

## Verdict

**Code checkpoint: provisionally accepted as a foundation. Do not advance or give final acceptance until must-fix items 1–5 are closed.**

The safety rails mostly hold:
- The server enforces roles.
- Corrections clear the stored result.
- Classification rechecks the case revision before saving, so a case that changed during classification is not overwritten.
- Register versions are unique and only go up, and a revert adds a new version.
- The audit chain detects edits, gaps and a cut-off tail.
- The pipeline removes any code that is not ready for approval.

But five defects break approval, revert, evaluation reporting or honest failure in ordinary use. I reproduced each one.

**Full hackathon readiness: not ready.** Main reasons:
- No live LLM transport has been verified, and the Anthropic adapter is wrong (item 3).
- A realistic supplier text never reaches "ready for approval" (item 6).
- `/eval/latest` can never show a real result (item 2).
- There are only 4 held-out cases.
- All 26 woven DEV annotations end in a hold.
- Footwear is absent.
- The UI has never been run against the real API (item 8).

## Must fix before accepting or advancing

1. **The "tariff edition" is the date the files were last modified, not a real edition** (`data/hts_table.py:76,81`; `api/main.py:64-68`; `engine/pipeline.py:234`).
   - The edition string is built from the data files' modification dates. Today it is the date the repository was copied (06:51 UTC), not the USITC release. `data/REPORT.md:8` and the notes say "2026 HTS Revision 23".
   - Approval checks the edition with `load_table()` (chapters 61, 62 and 64). Classification uses `load_table(['61','62'])`.
   - Reproduction: on a scratch copy, I changed only the date on the chapter 64 file. Classification still gave `HTSUS export 2026-11-29`, while approval's check gave `HTSUS export 2026-01-01, 2026-11-29`. They no longer match, so every approval returns 409.
   - The same problem hits every revert after a clean clone, a `git pull` or a OneDrive sync on another day: "Historical code/edition requires fresh classification", even though the table did not change.
   - Fix: read the edition from a tracked constant or manifest (for example `2026 HTS Revision 23` plus a SHA-256 of the three JSON files), and use the same chapter set in both places.
2. **`/eval/latest` can never show a real report, and the eval cache stores LLM failures as if they were real abstentions.**
   - `eval/run_eval.py:135` never passes `tariff_edition`, so `build_report` falls back to `"unknown"` (`eval/metrics.py:46`). Then `api/main.py:116-120` drops every report whose label contains "unknown".
   - The extractor turns every provider error into a `__extraction__` conflict and does not raise (`engine/extractor.py:162-164`). So `predict` returns normally, and `cached_prediction` writes that result to the cache for good (`eval/run_eval.py:76-80`).
   - Effect: one timeout or rate-limit during a live run becomes a permanent cached "abstained", which lowers accuracy and raises the abstain rate. A run with no API key at all looks like a real 0%-accuracy report.
   - Fix: pass `load_table().edition`. In `predict`, raise when the FactSet has an `__extraction__` conflict, so failures are never cached.
3. **The Anthropic adapter sends the API key in the wrong header, and missing extraction looks like a data conflict** (`engine/llm.py:376`; `engine/pipeline.py:217-218`; `api/main.py:247`).
   - Anthropic API keys go in `x-api-key`. `Authorization: Bearer` is only for OAuth tokens. The version `2026-10-21` is valid.
   - With a real key, every call would fail, the error would be swallowed, and every case would go to broker review.
   - Reproduction 2: with no LLM configured, `/classify` returns 200 with only "Unresolved conflicting or rejected facts require broker review". The supplier email then asks the supplier to confirm `__extraction__`.
   - Fix: switch to `x-api-key`. Copy the conflict explanation into `gate_reasons` when the name is `__extraction__` or `__documents__`. Leave names starting with `__` out of the supplier email.
4. **An approval is not tied to the result the broker actually saw** (`api/main.py:229-240`).
   - Reproduction 4: the broker sees `6109.10.0012`. An analyst then corrects a fact and reclassifies. The broker's click approves `6109.90.1007`, under an unrelated SKU (`SOMEONE-ELSES-SKU`) that also replaced that SKU's active entry.
   - This undercuts the main "a broker approves" claim.
   - Fix: add an optional `expected_hts_code` (or result `created_at`) to `Approve`, return 409 when it does not match, and have the UI send it. When the case already has a SKU, require that SKU.
5. **A correction with a mistyped fact name blocks the case for good** (`api/main.py:212-227`; `engine/pipeline.py:219-230`).
   - Any snake_case name is accepted. Reproduction 3: `fibre_compositon` returned 200. After that, every classification says "Invalid fact or provenance: fibre_compositon" and the case can never reach ready.
   - There is no way to remove an override, and setting `value: null` also counts as invalid.
   - A wrong-type value (for example an enum value that is not allowed) is accepted the same way and fails later.
   - Fix: return 422 unless the name is in `fact_specs()` and the value passes `valid_value` (or is null). In `overlay`, treat a null value as "unknown" by leaving the fact out rather than inserting it.

## Should fix

6. **The grounding rules are too strict, so realistic text never gets a code** (`engine/extractor.py:84-91,148-150`; `engine/pipeline.py:284-285`).
   - The only path that reaches ready (the integration test, `tests/integration/test_workflow.py:11`) feeds lines like `thermal: false`.
   - Reproduction 1: "Men's short-sleeve crew-neck T-shirt … 100% cotton jersey knit, solid navy. Hemmed bottom, no lining." The extractor rejected correct readings with exact source spans (`all_white`, `bottom_tightening`, `thermal`) as conflicts, so the case went to broker review.
   - Reproduction 1b: when the LLM rightly leaves those out, the case is held for supplier information and asks for `body_height_cm`, `coated_fabric_heading`, `front_closure` and `garment_size_range` for a men's T-shirt. This happens because nodes carry forward every earlier node's `facts_used`, and the pipeline adds all of them to the missing list.
   - Fix: add only `Required fact:` reasons to the missing list. A boolean that has a valid span but no lexical match should stay as a low-confidence fact the broker can see, not be turned into a conflict. Keep the rule against inferring a fact from silence. This is a must-fix for the "works beyond the demo" criterion (30%).
7. **A corrected declared value loses its USD unit, so no duty is estimated** (`api/main.py:219`). Reproduction 5: the duty is 16.5 before the correction and `None` after correcting the value to 200. Fix: set `unit=spec.unit`.
8. **The UI has never run against the real API.**
   - All 5 end-to-end tests run in mock mode (`web/src/api/client.ts:20-22`). The brief's own first-checkpoint check, a "real local API wiring smoke test", was not met.
   - The default CORS origins allow only port 5173, but Playwright previews on port 4173 (`api/main.py:134`, `web/playwright.config.ts:10`).
   - The mock approves any result that has a code, whatever its gate (`web/src/mocks/mockStore.ts:404`). The server does not.
9. **The gate is chosen by searching message text** for words like 'conflict', 'invalid' or 'instructions' (`engine/pipeline.py:298-299`). Rewording a message silently changes the gate. Fix: use typed issue kinds.
10. **Anonymous requests add audit rows without limit** (`api/main.py:149-153`). Five unauthenticated GETs added five rows. This matters only if the API is ever exposed. Fix: rate-limit, or skip auditing requests that have no headers at all.
11. **The UI has no question text for the `subheading` node** (`web/src/lib/labels.ts:78-87`). The pack's own `DecisionNodeSpec.question` exists and should be used instead.

## Checked and found sound

- The role matrix matches PLAN, and denied requests are audited.
- Write transactions use `BEGIN IMMEDIATE`, and `(sku, version)` is a primary key.
- After a slow classification the revision is rechecked, and a changed case returns 409.
- A correction clears the result and the drafts, and approving after a correction returns 409.
- A revert adds a new version and keeps the history.
- Audit verification catches body edits, gaps and a cut-off tail (through the `audit_head` row). Like the known limit, it cannot catch a full rewrite of the chain.
- The final code must exist in the table, belong to one of the pack's chapters, and come from a fully decided path. Otherwise the code is set to null.
- LLM errors do not expose keys or response bodies. Packs never call an LLM.
- Legal excerpts come from the tracked notes in `data/raw/notes`. If an excerpt is missing, the `TODO` fallback blocks approval.
- Drafts are stored with `sent=False`.

## Not checked

- I did not rerun the full test suite. I reused the parent's results: 361 tests in a clean clone, and 62 after the cutoff.
- No held-out data, no live provider, and no check of the OpenAI or Google request formats.
- Not read: the woven and knit pack internals beyond the traced paths, the data scripts, how the splits were built, and source provenance. The known limits stand as written: 4 held-out cases, the woven 20/6 DEV annotations all hold with 3 overlaps and 2 IDs missing from the final DEV set, and footwear is absent.
- Not checked: the UI visuals.
- Also noted: `hub/BOARD.md` has no Tariff Trail rows yet.
