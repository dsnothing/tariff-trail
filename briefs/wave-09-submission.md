# Wave 09 — submission readiness (locked by Overseer, Claude Opus 5.5, 2026-11-30)

Deadline: **Tue 1 Dec 2026, 03:30 Eastern (Toronto)**. Submissions go through
https://www.studentchakra.com/hackathons/2 (rules: https://accountable-agents.devpost.com/rules).
Nobody in this wave submits, deploys, uploads, publishes or uses the user's identity.

Mandatory items we must evidence: working prototype that accepts inputs not chosen ahead;
recorded complete workflow; >=3 typed, inspectable decisions with why (rule / model / LLM);
sources, state, roles, confidence, escalation, undo; >=10 test cases incl. >=3 failure cases;
one RECORDED incorrect decision and how it was handled; description, tech, source, team,
development process.

## Shared rules for every worker

- Shared checkout, disjoint ownership (OPT-08). **No `git add`, commit, branch, stash, reset.**
  Do not edit PLAN.md, HANDOFF.md, README.md, BOARD.md, contracts/ or files owned by another card.
  The Overseer integrates and commits.
- Do not stop or touch the user's servers: ports **8000, 5173, 5174**, or their browser tab.
  Use only the ports assigned to your card and a temp SQLite DB (`TT_DB_PATH`).
- Never print, log, write or commit an API key. Never paste provider response bodies into files.
- Never read, tune on, or report numbers from `data/processed/eval_cases_test.jsonl` (held-out).
- Synthetic or fake-transport output is always labelled **SIMULATED EXTRACTION**. Never call it live.
- Working verification commands (dry-run by Overseer 2026-11-30):
  - `.venv/Scripts/python.exe -m pytest tests/engine tests/test_contracts.py -q --basetemp tests/.tmp-<card>` (85 pass)
  - full suite: same with `tests` (476 pass at 4c7b530)
  - web: `cd web; npm.cmd run build`, `npm.cmd run test:e2e`, `npm.cmd run test:e2e:real` (run sequentially)

## Card C9 — Codex (L3): live diagnosis + fresh-input evidence + test-case pack

Owned: `engine/llm.py`, `scripts/live_smoke.py`, new `scripts/submission_cases.py`,
new `tests/engine/test_llm_diagnostics.py`, new `tests/eval/test_submission_cases.py`,
`eval/live/`, `evidence/submission/live/`, `evidence/submission/cases/`, `handoffs/CODEX-09.md`.

1. **Sanitized diagnostics (OPT-09) before any live call.** `LLMError` gains safe attributes
   `kind` (`timeout | http | network | incomplete | invalid_json | config`), `http_status`
   (int or None), `provider_status` (only the short enum string from the provider JSON error,
   e.g. `UNAVAILABLE`, `INVALID_ARGUMENT`; never the message), `finish_reason`, `latency_s`.
   The public message stays generic. The extractor's `__extraction__` conflict path must keep
   that diagnostic available to the smoke script (e.g. attach to the FactSet conflict
   explanation as `kind/status` only, or have live_smoke call the client directly first).
   Mocked unit tests for: 503 UNAVAILABLE, 400 INVALID_ARGUMENT, socket timeout, finish MAX_TOKENS,
   bad JSON — and a test that no key/body text appears in the error.
2. **Docs check, cheap.** Read the official Gemini API docs (ai.google.dev) for
   `generateContent` structured output and thinking configuration for Gemini 3.x models. If a
   thinking budget/level setting plausibly explains 170 s text timeouts or MAX_TOKENS, add an
   opt-in env var (e.g. `TT_LLM_THINKING=low`) for Google only, with a mocked test. Cite the URL
   in the handoff. No speculative rewrites.
3. **Bounded live run: at most 6 provider calls this wave, total.** Key is in the secret file
   whose path the task brief gives; load it into the process env only. Config:
   `TT_LLM_PROVIDER=google TT_LLM_MODEL=gemini-3.8-flash TT_LLM_TIMEOUT_S=170`. Priorities:
   (a) one text extraction, (b) one scanned-PDF OCR, (c) up to 3 **fresh inputs** written today
   that are not in any repo fixture or eval file (e.g. a new knit hoodie spec, a woven shirt spec
   with a fibre conflict, a non-apparel item), through the real pipeline end to end. Retry a 503
   at most once, with a pause. Record every call (diagnostic fields, latency, gate, facts,
   missing facts) to `evidence/submission/live/live-2026-11-30.json` and a short `.md`.
   If capacity still fails, stop at 6 and record the blocker honestly.
4. **Judge-readable test-case pack**: `scripts/submission_cases.py` runs **>=12 cases** through
   the real engine (pipeline + packs + gates) and writes `evidence/submission/cases/cases.json`
   and `cases.md`. Extraction comes from a deterministic recorded fake transport, so every
   row is marked `SIMULATED EXTRACTION` unless it is a row copied from the live file in step 3
   (marked `LIVE`). Include **>=4 failure cases**: inputs where the system must refuse,
   escalate or abstain (prompt injection, fibre conflict, missing composition, out-of-scope
   item, woven abstention) AND at least one honest known weakness where the system output is
   not what a broker would want (show it, do not hide it). Columns: id, input summary,
   expected outcome, actual gate, actual code, decision trail (decision name, method
   rule/model/LLM, why), pass/fail, evidence pointer. Source cases from
   `eval/cases/adversarial/*.json`, `eval/cases/synthetic_dev.jsonl`, and dev rulings only.
   A test asserts the script runs offline and the counts hold.
5. `handoffs/CODEX-09.md` <=15 lines: changes, checks with exact output, live result per call,
   open risks. Run the engine subset and the full Python suite once at the end.

## Card A9 — Antigravity (L4/L5): visual + keyboard QA and recorded workflow

Owned: new `web/e2e/record-workflow.spec.ts`, new `web/playwright.record.config.ts`,
new `web/e2e/qa-keyboard.spec.ts`, `evidence/submission/video/`, `evidence/submission/qa/`,
`handoffs/ANTIGRAVITY-09.md`. Small CSS/a11y fixes in `web/src/` only for real QA findings,
each listed in the handoff (no redesign, no new features).

Ports: API **8792** (temp DB), UI **4182**. Reuse the pattern of `web/e2e/serve-api.mjs`
(real FastAPI, only the LLM transport faked) with your own copy if the port is hard-coded.

1. Read `C:/Users/ds980_ugnlatu/OneDrive/Documents/ChatGPT/Skills & Efficiency/UI-ENTRY.md`
   fully and follow its QA guidance.
2. **Recorded complete workflow** (Playwright `video: 'on'`, 1280x800, slowMo so a judge can
   follow, on-screen caption overlay injected by the spec): analyst pastes a new supplier spec
   -> classify -> show the decision chain with method and confidence -> show sources/provenance ->
   **incorrect decision**: the extraction gets one fact wrong (e.g. construction or fibre), the
   proposed code is wrong, the analyst sees the source text, overrides the fact with a note ->
   reclassify -> broker approves -> register v1 -> (second incorrect decision path) a broker
   approval is found wrong -> revert to prior version -> audit log + `audit/verify` ok.
   Also show one escalation (injection or conflict) and a role denial (analyst cannot approve).
   Caption on screen from start: "SIMULATED EXTRACTION — LLM transport replaced by a recorded
   response; tariff rules, gates, approvals, audit and undo are the real system."
   The spec must read API/UI base URLs from env (`REC_API`, `REC_UI`) so the Overseer can rerun
   it against a live-key API later without edits. Keep the original `.webm` files; copy them to
   `evidence/submission/video/` with a `README.md` timestamp index of what happens when.
3. **QA**: screenshots at 375 and 1280 for each workflow screen to `evidence/submission/qa/`,
   keyboard-only walk (Tab order, visible focus, Enter/Space, no traps), and `qa-keyboard.spec.ts`
   asserting focus visibility and reachability of the main actions. Record findings with severity.
4. Run `npm.cmd run build`, `npm.cmd run test:e2e`, `npm.cmd run test:e2e:real` and your record
   config, sequentially. Do not claim any check you did not run.
5. `handoffs/ANTIGRAVITY-09.md` <=15 lines.

## Overseer (Claude) — L7/L0

`docs/submissions/` (description, decision map, accountability, test cases summary, development
process, team placeholders, access checklist), PLAN.md deadline/status correction, integration
commits, independent Sonnet rubric gate, final package index `evidence/submission/README.md`.
