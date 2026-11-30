Status: done. Codex L3 builder; skills: karpathy-guidelines, pdf, systematic-debugging. Local capability available; independent evaluation intentionally inaccessible.
Files: engine/ingest/ocr.py ? Windows.Media.Ocr via SoftwareBitmap/DataWriter and native completion callbacks; Windows 10/11 + OCR language; 32M decoded pixels, 30s deadline, two workers, no sockets/temp files.
Files: engine/ingest/pdf.py ? text layer first, ~300 dpi local OCR, five OCR pages, explicit local/provider/off, page limitations and engine provenance; no hidden cloud fallback.
Files: engine/ingest/photo.py ? local visible_text survives vision failure; provider observations and the photo LIMIT remain; unreadable text withheld.
Files: contracts/models.py ? planned additive local_ocr method, derivation engine/version/language/local, and segment derived_by. Contract deltas versus plan: none.
Files: contracts/schemas/SourceDocument.schema.json ? regenerated selectively using the existing generator model list/serialization; extra ownership authorized by Overseer.
Files: requirements.txt ? seven pinned Windows-only PyWinRT dependencies; installed successfully into .venv.
Files: README.md ? OCR/Windows setup, status check, English language installation, unsupported OS, and TT_OCR_ENGINE guidance.
Files: tests/test_ocr10.py ? 26 tests; actual Windows engine, offline FastAPI uploads, strict socket blocking, rotations/skew, safety limits, provenance, 0.75 cap and injection revalidation. Full suite: 520 passed, 1 existing deprecation warning, 279.05s.
Files: tests/test_ingestion08.py ? only four legacy OCR tests explicitly select provider mode: test_pdf_ocr, test_text_pdf_and_mixed, test_pdf_render_and_tokens, test_empty_ocr_limitation.
Files: eval/ocr_dev/** ? own generator/truth/scorer/evidence; synthetic n=72, passes=71 (98.61%); availability 100%; latency p50/p95 1.950/5.988s. No independent-set access.
Files: web/src/components/SourceDocumentViewer.tsx ? truthful Product photo fallback label.
Files: web/src/types/generated/SourceDocument.ts ? regenerated; npm run build passed.
Files: handoffs/CODEX-10.md ? this handoff. Risks: independent accuracy remains pending; one combined-degradation Courier style code fails. No provider calls, git writes, user-server changes or secrets reads.
Dev breakdown: n=6/group; clean, blur, noise, JPEG, low contrast, small text, 90/180/270 rotations, skew +7/-6 each 6/6; combined 5/6. Wilson95 92.54%?99.75%; critical recall 99.893%; CER 2.93%; all 72 callback outputs matched the prior pixel algorithm.
