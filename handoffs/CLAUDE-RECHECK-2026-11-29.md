# Claude recheck: Tariff Trail repaired checkpoint c6f768e

- Commit reviewed: `c6f768e11fbba07359a81500444e65828c7987bf` (HEAD of `projects/tariff-trail`). The only uncommitted change in the checkout is `handoffs/CODEX-EXECUTION.md`, which this report does not cover.
- Reviewer: Claude Opus 5.5, an independent L6 recheck requested by the parent T3 thread after the 2026-11-29 04:10 Toronto cutoff. It follows the original review, `handoffs/CLAUDE-CHECKPOINT-2026-11-29.md`.
- Skills: ponytail-review and karpathy-guidelines, both read in full.
- Capability gaps: I made no live or paid provider calls and did not read held-out data. The repository was read-only for me, apart from adding this file.
- What I read: the original report, `briefs/codex-07-claude-fixes.md` and the full source diff from 975bb56 to c6f768e. I also read the code connected to each finding: `api/main.py` (classify, correct, approve, draft, revert, `overlay`, `latest_reports`), `engine/{extractor,pipeline,llm}.py`, `data/hts_table.py` with its manifest, `eval/run_eval.py`, the hold reasons in both packs, `web/src/{App.tsx, components/CaseViewScreen.tsx, api/client.ts, mocks/mockStore.ts}`, and the new tests and the real-API browser spec.

## Verdict in plain words

**Code checkpoint: not yet accepted. Two small new defects (A and B below) must be fixed first. All five original must-fix items are closed in the API and engine.**

- Defect A means the real UI cannot see the SKU a case is bound to. The broker then hits a dead end, or the register records the case id as the SKU.
- Defect B means a case held for supplier information produces a supplier email that does not ask for the missing fact.
- Each fix is a few lines plus one regression test. After that, the parent can accept the checkpoint by running the named tests. No further full review is needed for the items closed below.

**Hackathon readiness is a separate question, and the answer is still no.** The code fixes do not change these points:
- No live LLM provider has been verified.
- There are only 4 held-out cases.
- All woven DEV annotations end in a hold (20 original and 6 supplement).
- Footwear is absent.
- The visual gate (screenshots at 375px and 1280px, keyboard and focus checks) has not been run.
- The clean-clone run of c6f768e is still pending.
- The rubric gate has not been scored.

Nothing in this report is a claim about live model accuracy or performance.

## Original findings: status

| # | Original finding | Status | Evidence |
|---|---|---|---|
| 1 | The edition came from file modification dates, and approval and classification compared different chapter sets | **Closed** | `data/hts_table.py:72-99` hashes all three tracked chapter files with line endings normalized and checks them against `data/raw/hts/manifest.json`. It refuses to start if the bytes differ, or if someone adds a release name that has not been verified. The edition no longer depends on which chapters were requested. The label says "content-addressed snapshot" and does not claim Revision 23, which is truthful. Tests in `tests/data/test_hts_table.py` cover timestamps, a copied tree, and a change to an unrequested chapter. One documentation leftover is item E below. |
| 2 | `/eval/latest` could never show a report, and provider failures were cached as abstentions | **Closed** | `eval/run_eval.py:156-163` passes the real edition to the report. Strict mode raises `ExtractionUnavailable` before anything is written to the cache (`engine/pipeline.py:179-193`, `eval/run_eval.py:90-105`). The cache key now fingerprints source bytes, legal notes, prompt, schema, provider and model. Tests in `tests/eval/test_provenance.py` show a report passing the `/eval/latest` filter, a failure writing neither a cache entry nor a report, and a retry succeeding. I reproduced the strict raise myself (R7). |
| 3 | The Anthropic key was sent in the wrong header, and missing extraction looked like a data conflict | **Closed** | `engine/llm.py:39` now uses `x-api-key`. The fake transport in `tests/integration/test_review_api.py:26-29` asserts that `x-api-key` is present and `Authorization` is absent. In R7 the gate reasons say "Fact extraction provider unavailable; no facts inferred." and the supplier email no longer contains `__extraction__`. One small follow-up is item G. |
| 4 | An approval was not tied to the result the broker saw | **Closed at the API.** The UI wiring is incomplete (new item A). | `api/main.py:266-283` requires `expected_result_created_at`. A missing or badly formed value returns 422 and a stale one returns 409. The SKU of a bound case must match, and the first approval binds an unbound case. R5: the stale timestamp gave 409, a wrong SKU gave 409, and the current identity gave 200. The same instant written with a different time-zone offset is accepted, which is correct. The mock enforces the same rules (`mockStore.ts:415-429`). |
| 5 | A mistyped correction blocked a case for good | **Closed** | `api/main.py:235-264` validates the name and the raw JSON type against `FactSpec`. A null value withdraws the fact, the unit comes from `spec.unit`, and a legacy typo override can be cleared with null. R6: a misspelled name, `"false"` for a boolean, `True` or `"200"` for a number, a disallowed enum value, and a composition that does not add up to 100 all returned 422. A null withdrawal removed `thermal` and the next classification asked only for `thermal`. |
| 6 | Realistic text never reached ready, and the missing list included facts the branch never needed | **Closed** | R2: plain supplier prose ("solid navy … No bottom tightening … non-thermal casual shirt") reached `ready_for_approval` with code 6109.10.0012 and an estimated duty of 16.5. R1: the original prose ("Hemmed bottom, no lining") held for the supplier with `missing_facts == ['bottom_tightening']`, so a fact is not invented from silence. R1b: a wrong claim made from "Hemmed bottom" was rejected and went to broker review. A "thermal waffle" wording gets confidence 0.6 and goes to review. |
| 7 | A corrected value lost its USD unit | **Closed** | R5: the unit stayed `USD` and the duty became 33.0 after correcting the value to 200. |
| 8 | The UI had never run against the real API | **Mostly closed** | `web/e2e/real-api.spec.ts` drives the built bundle against the real FastAPI app, SQLite, extractor and packs, with only the HTTP transport faked. The CORS list now includes port 4173. However, the spec types the SKU by hand before every approval, which hides item A. The mock's correction rules do not match the server (item C). |
| 9 | The gate was chosen by searching message text | **Closed** | `engine/pipeline.py` sets a typed `requires_review` flag wherever review is needed. The supplier-hold branch no longer reads any message wording. Both packs' hold reasons ("Required fact:" and "Missing or unsupported facts:") feed the missing list. |
| 10 | Anonymous requests added audit rows without limit | **Partly closed** | Requests with no headers no longer write rows (`api/main.py:172`). Requests with junk headers still add one row each: R8 added 5 rows from 5 GETs with only `X-Actor: x`. This is fine for a local demo (item F). |
| 11 | The UI had no question text for the `subheading` node | **Closed** | `web/src/lib/labels.ts:83` adds it, and the real-API spec asserts it. |

## Must fix before accepting the code checkpoint

A. **The real API never returns the case's SKU, so the UI cannot show it, prefill it, or recover from a SKU mismatch** (`api/main.py:202`; `web/src/components/CaseViewScreen.tsx:36,87,125`).
   - **What this is:** `GET /cases/{id}` returns only `documents`, `facts`, `result` and `drafts`. The UI reads `bundle.sku` to prefill the "SKU to save in register" field. When that field is empty, the UI falls back to `bundle.case_id`.
   - **Problem:** In real mode, `bundle.sku` is always undefined. R3 confirms the response keys are `['documents', 'drafts', 'facts', 'result']`.
     - Case created with a SKU: if the broker does not retype the SKU exactly, the approval is sent with the case id. R4 shows the server answers 409 "SKU does not match this case. Refresh the case and use its assigned SKU." Refreshing cannot help, because the API never sends the assigned SKU.
     - Case created without a SKU: the fallback silently binds the 32-character case id as the SKU in the register, permanently.
     - The mock returns `sku`, so mock mode hides the problem. So does the real-API browser test, which fills in the SKU by hand.
   - **Fix:**
     - Add `'sku'` to the keys returned by `get_case`.
     - In `CaseViewScreen.tsx:87`, drop the `|| bundle.case_id` fallback and require a non-empty SKU.
     - In `real-api.spec.ts`, assert that the field is prefilled with `BROWSER-TEE` before approving, instead of typing it.
   - **If we skip it:** The headline broker approval fails, or saves the wrong key, for any broker who trusts the form.

B. **The supplier email ignores the facts the decision tree actually needs** (`api/main.py:288-291`).
   - **What this is:** The email lists `facts.missing` plus conflict names. `facts.missing` holds only the facts declared as required. Facts a branch needs (the "Required fact:" reasons) appear only in `result.missing_facts`.
   - **Problem:** R1 is the exact supplier-hold case. The gate says `needs_supplier_info` with `missing_facts == ['bottom_tightening']`, but the draft email asks for the generic "construction, fibre composition, intended wearer and product features." So the one action this gate exists for asks the supplier for the wrong thing. No test covers it.
   - **Fix:** When `case['result']` exists, include its `missing_facts` in `missing`, keep the `__` filter, and add one assertion to `tests/integration/test_review_api.py` that the R1 email names `bottom_tightening`.
   - **If we skip it:** The supplier email can never close the hold, and the demo of the supplier path looks broken.

## Should fix

C. **The mock accepts any correction** (`web/src/mocks/mockStore.ts:360-387`). It accepts any fact name and any value type, and a null value inserts a fact with a null value. The server returns 422 for the first two and treats null as withdrawing the fact. If the demo is ever hosted in mock mode, judges would see behavior that the real system refuses. Fix: mirror the server's name, type and null rules, or show a "demo mode: corrections are not validated" note.

D. **A bad legacy correction is not named in the gate reasons** (`engine/pipeline.py:54-56`). The legacy test reproduces it: the gate reasons say only "Unresolved conflicting or rejected facts require broker review." They do not name `fibre_compositon`, so the user has to guess which override to clear. Fix: add `'__overrides__'` to the conflict names whose explanation is copied into the gate reasons.

E. **`data/REPORT.md:8` still says "Tariff edition: HTSUS export 2026-11-29".** That is the old modification-date label. This is documentation only, but submission copy may quote it. Fix: regenerate it with `data/scripts/build_eval_cases.py`, which already uses `table.edition`, or edit the line.

## Nice to have

F. **Junk demo headers still add one audit row per request** (`api/main.py:172`). Rate-limit only if the API is ever exposed.

G. **After a provider outage, the supplier email asks for facts the document already contains** (R7: it asks for fabric_construction, fibre_composition and garment_category). Consider refusing the supplier draft while an `__extraction__` conflict exists.

H. **Woven legal references use the table snapshot hash as their edition** (`packs/apparel_woven_62/__init__.py:102,209,358`). The knit pack uses the notes' own edition line instead. This was already there before c6f768e.

Residual risk I accept: the approval identity is the result timestamp, which has microsecond precision, as the brief's locked design chose. Two different results would have to be created in the same microsecond to collide, and classification takes much longer than that.

## Tests and reproductions actually run

- Targeted pytest at c6f768e: **186 passed**, with 1 TestClient deprecation warning. Files run: `tests/engine/test_checkpoint_engine.py`, `tests/engine/test_engine.py`, `tests/eval/test_provenance.py`, `tests/eval/test_runner.py`, `tests/integration/test_review_api.py`, `tests/integration/test_review_engine.py`, `tests/integration/test_workflow.py`, `tests/api/test_api.py`, `tests/data/test_hts_table.py`.
- The first attempt failed with 94 setup errors. The cause was the machine, not the code: Windows refused access to pytest's default temporary folder (`%TEMP%\pytest-of-…`). Rerunning with `--basetemp` pointed at my scratchpad gave the result above.
- Scratch reproductions were run outside the repository, with temporary SQLite files, a fake LLM, and the network blocked:
  - R1 to R8 cover realistic and original prose, a wrong boolean claim, the SKU field in the response, the UI fallback, stale identity and duty, invalid and null corrections, a provider failure through the API and in strict mode, and audit rows from anonymous requests.
  - A separate run injected a legacy typo override to check item D.
  - Scripts: `C:\Users\DS980_~1\AppData\Local\Temp\claude\159ddc85f3e05f76\dd1ac666-ffc0-4b6a-ba1c-957715a9f5be\scratchpad\recheck\repro.py` and `C:\Users\DS980_~1\AppData\Local\Temp\claude\159ddc85f3e05f76\dd1ac666-ffc0-4b6a-ba1c-957715a9f5be\scratchpad\recheck\legacy.py`.
- Not rerun by me, and taken from the parent's report: the full suite (424 passed), the production web build, the 6 mock browser tests and the 1 real-API browser test. I found item A by reading the code and reproducing it against the API, not by running the browser.
- Not checked: a clean clone of c6f768e, live providers, the OpenAI and Google request formats, held-out data, UI visuals, and pack internals beyond the traced paths.

Verdict: fix A and B first. Then the code checkpoint can be accepted. Hackathon readiness stays pending for the reasons listed above.
