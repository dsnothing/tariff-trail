# FINAL-UI Handoff — Honest PDF & Experimental OCR Copy/Fallback

- **Role / Skills / Gaps:** L4/L5 (Antigravity, Gemini 4 Neon medium); skills: `UI-ENTRY.md` workflow, `unslop-ui/SKILL.md` (copy restraint); gaps: none (no swarm needed or used).
- **Status:** done. No git writes/commits, no shared file edits, port 5174 untouched, uncommitted DEV evidence preserved.
- **Changed files:**
  - `web/src/components/NewCaseScreen.tsx`: clarifies text-layer `.pdf` is supported, scanned PDF OCR is experimental and optional and may fail or miss text, and provides a one-click `Paste text` fallback in both `file-mode-helper` and file-mode error alerts (`fallback-paste-text-button`, `error-fallback-paste-text`). Separates product photo guidance without removing existing photo constraints; no 95% or OCR accuracy claims; local OCR and API contracts unchanged.
  - `web/src/components/SourceDocumentViewer.tsx`: labels `ocr` segments as `Experimental OCR` (`Experimental OCR, page N`) and renders an `.alert-warn` notice (`ocr-experimental-notice`) advising broker verification against the original file or paste/edit fallback when a document includes `ocr` segments.
  - `web/e2e/ingestion-modes.spec.ts`: adds focused assertions for the new file-mode copy, both `Paste text` fallback buttons, absence of `95%` wording, and UI rendering of the `Experimental OCR` badge/notice on a mock `ocr` segment (UI display check only — not an OCR engine or accuracy pass claim).
- **Verified:**
  - `preview_status`: checked first (`available: false`, no active T3 preview tab; user's port 5174 untouched).
  - `npm.cmd run build` (in `web/`): passed (`✓ built in 1.96s`, 0 TypeScript errors).
  - `npx.cmd playwright test e2e/ingestion-modes.spec.ts` (independent port 4173): `2 passed (10.7s)`.
- **Open risks:** Live scanned-PDF OCR error copy still depends on backend responses; `error-fallback-paste-text` mitigates any file-mode error by offering an immediate switch to `Paste text`.
