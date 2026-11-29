# Card antigravity-08: truthful ingestion modes in the UI

Lanes L4 and L5. Read first: `briefs/ingestion-08-plan.md` (locked API, SourceDocument fields, ownership). Types are already regenerated in `web/src/types/generated/SourceDocument.ts`; do not edit generated files or backend code. No redesign: reuse the existing styles and layout.

## Build

1. `web/src/components/NewCaseScreen.tsx` (currently reads files with `file.text()` around line 50): three modes in one control: "Paste text", "Upload file" (accept `.txt,.pdf,.png,.jpg,.jpeg,.webp`, 8 MB client check), "Product URL". Pasted text keeps `POST /cases`. Files (all types, including .txt) go base64 to `POST /cases/file`; URLs go to `POST /cases/url`. Short honest helper text per mode, e.g. photos: "A vision model describes what is visible. Fibre content, weight, value and origin cannot be read from a photo and will be requested from the supplier." Show API `detail` messages for 4xx/5xx exactly, with a plain fallback.
2. `web/src/api/client.ts`: `createCaseFromFile`, `createCaseFromUrl`, and `fetchOriginal(caseId, docId)` (sends demo auth headers, returns a Blob for an object URL). Response type `{case_id, origin, limitations}` in `web/src/types/api.ts`.
3. `web/src/mocks/mockStore.ts` (demo mode): must not pretend to fetch, OCR or see photos. Text files may work; PDF, image and URL return a clear error: "Demo mode cannot read PDFs, photos or web pages. Start the API to use this." 
4. `web/src/components/SourceDocumentViewer.tsx`: an origin label (Pasted text, Uploaded text file, Web page from <host of source_url>, PDF with N pages, Product photo — described by <model>), segment-aware rendering: page markers, `ocr` marked "OCR, page N", `observation` marked "Model observation — not a supplier statement", `visible_text` marked "Text visible in photo", `limitation` shown muted. A limitations list. When `has_original`, a "View original" button (image inline in the panel, PDF as download). Fact highlights must still use the same offsets.
5. Keep all 6 mock E2E specs and the real-API spec green. Add to `web/e2e/real-api.spec.ts` (separate API on 8769, temp DB, per the existing config): upload a small text-layer PDF fixture (create one under `web/e2e/fixtures/`) and see page provenance; submit `http://127.0.0.1/` as URL and see the "not allowed" error. If the backend endpoints are not merged yet when you get there, finish everything else, then run these last; report partial only if they still are not available.

## Done-check

`npm run build`, `npm run test:e2e`, `npm run test:e2e:real` in `web/`. Do not touch the user's servers on 8000, 5173, 5174 or the open demo tab. Screenshots of the new-case modes and a PDF/photo source view at 375 px and 1280 px into `handoffs/screens-08/`, plus keyboard and focus checks. Write `handoffs/ANTIGRAVITY-08.md` (at most 15 lines) and reply with the return envelope. Your screenshots are evidence for an independent reviewer; do not grade your own visual metrics.
