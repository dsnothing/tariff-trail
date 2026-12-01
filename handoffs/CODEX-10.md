Status: PARTIAL; the 95% accuracy goal is not met. L3 builder; skills: karpathy-guidelines, pdf, systematic-debugging; independent evaluation intentionally inaccessible.
Files: engine/ingest/ocr.py ? Windows first; aligned, confidence-selected offline numeric-line rereads; bounded cancellation/orphans; English fallback and safe missing-version errors.
Files: engine/ingest/pdf.py ? 90-second document OCR budget, remaining per-image time, explicit unread-page limitations and combined engine provenance.
Files: engine/ingest/photo.py ? local mode never accepts provider-transcribed printed text after local OCR failure.
Files: requirements.txt ? pinned rapidocr 3.9.2 and onnxruntime 1.24.4; model weights are bundled by package and SHA-checked.
Files: README.md ? local-only printed text, offline secondary setup/provenance, 30-second image and 90-second PDF limits.
Files: tests/test_ocr10.py ? deadline-compatible mocks and truthful secondary-engine provenance assertions.
Files: tests/test_ocr10_recovery.py ? 10 regressions for recovery, native buffer lifetime, fail-fast orphans, provider isolation, budgets, language/version handling and scoring.
Files: eval/ocr_dev/** ? 97 pinned images (41 EPA/USGS/DOE pages, 56 synthetic), 49 train/48 held-out, real engine outputs, reports, PDF/2500px probes; see REPORT-v3.md.
Files: handoffs/CODEX-10.md ? this new entry; all builder edits stayed in owned paths. The lead changed three legacy provider-photo tests separately.
Engines: Windows 10.0.26200; winrt-runtime 4.2.1 / OCR 4!10.0.28000.2957; RapidOCR 3.9.2 PP-OCRv6_rec_small / ONNX Runtime 1.24.4. No runtime downloads or character repairs.
Dev-test: 27/48 (56.25%; Wilson95 42.28?69.30%); real 6/20, synthetic 21/28; Windows-only 17/48; CER 6.23%, critical recall 93.25%, availability 100%, p50/p95 1.545/5.323s.
PDF/size: scanned PDF 1/8 exact passes, availability 100%, p95 6.274s; six real pages at 2500px all returned without error, p95 5.614s. All measurements blocked networking in-process.
Review fixes a?e: done. Tests: .venv/Scripts/python -m pytest -q -p no:cacheprovider --basetemp C:/Users/ds980_ugnlatu/AppData/Local/Temp/tt-ocr10-final-v3 ? 530 passed, 1 existing warning, 152.43s.
Risks: full-page critical-token accuracy remains poor; the corpus has related pages from six PDFs and no physical scans. No independent bench access, git writes, live provider calls, process/port changes or generated-type changes.

---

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

---

SUPERSEDED (lead, 2026-11-30): the RapidOCR reread, its rapidocr/onnxruntime pins and its test were removed after independent v1/v2 benchmarks showed no gain over HEAD; the shipped engine is windows.media.ocr only. See handoffs/LEAD-OCR-10-FINAL.md.
