# Current representative measurement (v3)

The current result is **27/48 held-out image passes (56.25%)**, with no engine errors/timeouts, p95 5.32 seconds, and 6/20 real-document-derived pages passing. The 95% goal is not met. Full scanned-PDF ingestion passed 1/8 preselected held-out pages. Read [REPORT-v3.md](REPORT-v3.md), not the historical easy synthetic-set result below.

The frozen corpus has 97 unique images (41 federal pages, 56 synthetic). `manifest-v3.json`, `freeze-v3.json`, and `engine-freeze-v3.json` pin the data and implementation. `sources-v2.json` pins the six EPA/USGS/DOE source PDFs and public-domain attribution. `test-final-v3.json` and `test-windows-v3.json` are the actual blocked-network paired measurements. The secondary engine's weights are bundled in pinned rapidocr 3.9.2 and SHA-checked by the wrapper. No independent bench files were accessed.

## Historical easy-set evidence (superseded)

# Builder OCR development evidence

This folder is entirely builder-owned synthetic development data. No independent
evaluation files, content, generators, seeds, or results were read or used.
These results measure this development set only; independent accuracy remains for
the separate evaluator to establish.

Run from the repository root with the Windows venv:

    .venv/Scripts/python eval/ocr_dev/generate.py
    .venv/Scripts/python eval/ocr_dev/run.py

`manifest.json` records 72 unique generated spec/label images, exact text, image
SHA-256, layout, source category, and degradation. All 72 are synthetic (0 real
source documents). Arial, Times New Roman, and Courier cover label, table-rule,
and two-column layouts. The generator uses a separate deterministic seed per item.
It renders 18-pixel small print or 30-pixel normal print; rotations are 0/90/180/270,
skew reaches +7/-6 degrees, and degradations include Gaussian blur, seeded speckle
noise, JPEG quality 40, low contrast, and combinations. This is a development set,
not a representative sample of physical scans. Font and degradation are correlated
in this small generated set, so its per-degradation rates should not be generalized.

`score.py` follows the locked plan: Unicode NFKC/lowercase, strip word-edge
punctuation while retaining numeric percentages, bag-of-words F1 >= .95, every
critical number/code/unit/fibre token present exactly, and an accepted read. It also
reports order-sensitive character error rate, critical-token recall, availability,
latency p50/p95, Wilson interval, and source/degradation breakdowns. Candidate text
is never repaired or combined. `run.py` validates each input hash before reading it.

The baseline (`results-baseline.json`) passed 48/72. Pixel probes showed that
Windows reads Courier's hyphen as an em dash even on an upright clean render, and
that percentile contrast clipping can erase faint percentage strokes. The final
wrapper keeps full grayscale contrast range and compares a narrower, sharpened
pixel pass against the native read. Orientation selection uses English-like word
quality; a small score bonus rewards intact numeric percentages and hyphenated
codes. The word list only ranks whole OCR candidates; it never changes characters.
Text angle is normalized around zero and used for a pixel deskew pass. Windows'
line order and table-cell words are retained.

`results-intermediate.json` retains the intermediate 67/72 result with contrast
clipping; `results.json` is the final development measurement. The raw tuning
probes and logs are retained to make the failure investigation inspectable.
No development images were removed or made easier after observing results.

`tests/test_ocr10.py` exercises the actual Windows engine and FastAPI upload API
with a temporary SQLite database, provider variables/keys removed, and external
socket connections blocked. Windows asyncio's internal loopback socketpair is
permitted for TestClient itself. The OCR wrapper uses native completion callbacks
and a bounded daemon worker, so it needs no asyncio loop or sockets. An additional
actual-engine test blocks even loopback connections during OCR. Tests cover rotations/skew, short/blank/corrupt/oversized inputs,
provider failure, explicit OCR modes, PDF limits, provenance, the 0.75 cap, and
instruction detection through the real extractor and classification pipeline.
Only fact proposals are stubbed; no cloud provider is called. Four legacy OCR tests
now explicitly select `TT_OCR_ENGINE=provider` to retain their original meaning:
`test_pdf_ocr`, `test_text_pdf_and_mixed`, `test_pdf_render_and_tokens`, and
`test_empty_ocr_limitation` in `tests/test_ingestion08.py`.

Role: Codex L3 builder. Selected full skills: karpathy-guidelines, pdf,
systematic-debugging. Capability gaps: no local OCR on non-Windows hosts;
Windows OCR language and PyWinRT packages must be installed. Independent evaluation
is intentionally unavailable to this builder. Source schema regeneration was
additionally authorized by the overseer; only SourceDocument.schema.json changed.
The existing schema generator's SCHEMA_MODELS and exact JSON serialization were
used selectively so fixtures and unrelated schemas were not rewritten.

Windows API reference: https://learn.microsoft.com/en-us/uwp/api/windows.media.ocr.ocrengine

## Final development measurement

71/72 items passed (98.61%); Wilson 95% interval 92.54%-99.75%. Availability 100%; critical-token recall 99.893%; mean order-sensitive CER 2.93%. Latency p50 1.950 s, p95 5.988 s per item on this shared Windows host.

| Degradation | Passed | Rate | p50 seconds | p95 seconds |
|---|---:|---:|---:|---:|
| blur | 6/6 | 100.00% | 1.614 | 2.254 |
| clean | 6/6 | 100.00% | 1.742 | 9.249 |
| combined | 5/6 | 83.33% | 1.545 | 2.020 |
| jpeg | 6/6 | 100.00% | 1.392 | 2.051 |
| low_contrast | 6/6 | 100.00% | 1.671 | 1.842 |
| noise | 6/6 | 100.00% | 1.513 | 1.862 |
| rotation180 | 6/6 | 100.00% | 4.129 | 9.528 |
| rotation270 | 6/6 | 100.00% | 3.625 | 5.988 |
| rotation90 | 6/6 | 100.00% | 3.904 | 8.345 |
| skew-6 | 6/6 | 100.00% | 4.606 | 5.106 |
| skew7 | 6/6 | 100.00% | 4.516 | 5.799 |
| small_text | 6/6 | 100.00% | 1.344 | 1.973 |

All inputs are synthetic. One combined-degradation Courier label failed on an exact style code. The final callback runtime returned exactly the same text on all 72 items as the preceding asyncio runtime; this comparison does not isolate latency from shared-host contention. The 95% target is not established for independent documents by this result; its lower confidence bound is below 95%.
