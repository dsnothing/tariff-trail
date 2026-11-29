# ANTIGRAVITY-08 Handoff — Truthful Ingestion UI & Provenance Viewer

- **Status:** done (L4 + L5; Gemini 4 Neon medium; skills: `frontend-design`, `UI-ENTRY` workflow; gaps: none).
- **Changed:**
  - `web/src/components/NewCaseScreen.tsx`: 3-mode tablist (`Paste text`, `Upload file`, `Product URL`), 8 MB check, base64 upload to `POST /cases/file`, URL to `POST /cases/url`, honest helper copy, exact API `detail` errors.
  - `web/src/components/SourceDocumentViewer.tsx` + `CaseViewScreen.tsx`: origin labels, segment-aware rendering (page markers, OCR, observation, visible text, muted limitations), limitations list, `View original` (inline image / PDF download) with preserved fact offsets.
  - `web/src/api/client.ts`, `web/src/types/api.ts`, `web/src/mocks/mockStore.ts`, `web/src/styles/app.css`: `createCaseFromFile`, `createCaseFromUrl`, `fetchOriginal`, honest demo refusal for PDF/photo/URL, responsive styles.
  - `web/e2e/fixtures/sample-cotton-tee.pdf`, `web/e2e/ingestion-modes.spec.ts`, `web/e2e/real-api.spec.ts`: mock + real-API E2E coverage.
- **Verified:**
  - `npm run build` in `web/`: pass (0 TS errors).
  - `npm run test:e2e` in `web/`: 8/8 passed (6 existing + 2 new).
  - `npm run test:e2e:real` in `web/`: 3/3 passed (existing + PDF provenance + blocked `http://127.0.0.1/`).
  - Keyboard arrow-key focus + 0px horizontal overflow verified at 375px and 1280px; screenshots saved to `handoffs/screens-08/`.
- **Contract deltas / risks:** None. `npm run build` touched CRLF/LF metadata on `web/src/types/generated/SourceDocument.ts` via `generate:types` with 0 content diff.
