# ANTIGRAVITY-09 Handoff — Visual + Keyboard QA & Recorded Workflow (Card A9)

- **Role / Skills / Gaps:** L4/L5 (Antigravity, Gemini 4 Neon medium); skills: `UI-ENTRY.md` QA workflow, `break-ui/SKILL.md`; gaps: none.
- **Status:** done. All sequential checks green; no git mutations; ports 8000/5173/5174 untouched.
- **New files:** `web/e2e/record-workflow.spec.ts`, `web/playwright.record.config.ts`, `web/e2e/record_api_server.py`, `web/e2e/serve-record-api.mjs`, `web/e2e/serve-record-ui.mjs`, `web/e2e/qa-keyboard.spec.ts`, `evidence/submission/video/tariff-trail-workflow.webm`, `evidence/submission/video/README.md`, `evidence/submission/qa/` (13 PNGs + `README.md`).
- **QA findings & fixes (`web/src/`):**
  - **[Medium — FIXED]** `web/src/styles/app.css`: `.btn` had `white-space: nowrap`, causing 51px horizontal overflow (426px > 375px) on `EvaluationScreen` at 375px; allowed wrapping under `@media (max-width: 520px)`.
  - **[Medium — FIXED]** `web/src/components/RegisterScreen.tsx`: revert dialog lacked initial focus and `Escape` dismissal; added focus to `#revert-note-input` + `Escape` handler, verified in `qa-keyboard.spec.ts`.
  - **[Low — OPEN, out of scope ("no new features")]** `CaseViewScreen.tsx` has no in-UI "Reclassify" button after a fact override clears `result`; recording spec triggers `POST /cases/{id}/classify` via API and refreshes.
- **Video:** `evidence/submission/video/tariff-trail-workflow.webm` (1280x800, 33.0s, SIMULATED EXTRACTION overlay on every frame; original preserved in `web/test-results-record/`; re-runnable via `REC_API` + `REC_UI`).
- **Verified sequentially (`web/`):**
  - `npm.cmd run build`: `✓ built in 1.41s` (0 TS errors).
  - `npm.cmd run test:e2e`: `10 passed, 1 skipped (10.7s)` (skipped = `record-workflow.spec.ts` gated on `REC_API`/`REC_UI`).
  - `npm.cmd run test:e2e:real`: `3 passed (20.1s)`.
  - `npx.cmd playwright test --config playwright.record.config.ts`: `1 passed (40.6s)`.
- **Open risks:** `record-workflow.spec.ts` asserts simulated extraction codes (`6109.90.1007` -> `6109.10.0012` -> `6109.10.0011`); live-LLM reruns may extract `100% cotton` correctly on pass 1.

## A9b Follow-Up — Full-UI Recorded Workflow (2:13)
- **Role / Skills / Gaps:** L5 (Antigravity, Gemini 4 Neon medium); pre-matched `UI-ENTRY.md` QA guidance; gaps: none.
- **Changes:** Rewrote `web/e2e/record-workflow.spec.ts` (zero `request.post` calls; 100% UI steps including `Classify again`, erroneous v2 thermal edit/approval, and Register revert dialog; complete-sentence captions >=5s/step; SIMULATED EXTRACTION bar on every frame) and raised `web/playwright.record.config.ts` timeout to 300s; `web/src/` untouched.
- **Video:** `evidence/submission/video/tariff-trail-workflow.webm` (1280x800, 02:13 / 133.3s via ffprobe; prior capture kept as `tariff-trail-workflow-v1-33s.webm`; `evidence/submission/video/README.md` updated with measured timestamps).
- **Verified sequentially (`web/`):** `build` `✓ built in 1.96s`; `test:e2e` `10 passed, 1 skipped (10.3s)`; `test:e2e:real` `3 passed (12.4s)`; `playwright.record.config.ts` `1 passed (2.4m)`.
