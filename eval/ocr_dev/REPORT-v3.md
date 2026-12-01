# Representative local OCR development measurement

**The locked 95% goal is not met.** This is builder-held-out development evidence, not independent evaluation.

Frozen held-out split: 27/48 (56.25%); Wilson 95% 42.28%–69.30%.
Windows-only ablation on the identical pixels: 17/48 (35.42%). The secondary engine wins 11 paired items and loses one.

Availability 100.00%; p50/p95 1.545/5.323 seconds. No errors, timeouts, or rejected in-scope images.
Mean order-sensitive CER 6.23%; aggregate critical-token recall 93.25%. Five items fail F1; 21 miss critical tokens.

| Source | n | Windows passes | Final passes | Final rate | Wilson 95% | CER | Critical recall | p95 seconds |
|---|---:|---:|---:|---:|---|---:|---:|---:|
| real-document-derived | 20 | 4 | 6 | 30.00% | 14.55%–51.90% | 13.79% | 84.02% | 7.101 |
| synthetic | 28 | 13 | 21 | 75.00% | 56.64%–87.32% | 0.84% | 98.45% | 1.794 |

| Degradation | n | Passes | Rate | Wilson 95% | Availability | CER | Critical recall | p50 / p95 seconds |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| blur | 3 | 0 | 0.00% | 0.00%–56.15% | 100.00% | 1.69% | 90.62% | 1.061 / 3.149 |
| clean | 4 | 2 | 50.00% | 15.00%–85.00% | 100.00% | 17.21% | 79.35% | 2.527 / 4.528 |
| combined | 3 | 2 | 66.67% | 20.77%–93.85% | 100.00% | 11.84% | 96.77% | 1.102 / 3.362 |
| jpeg30 | 3 | 0 | 0.00% | 0.00%–56.15% | 100.00% | 2.45% | 93.44% | 1.128 / 2.732 |
| jpeg70 | 4 | 2 | 50.00% | 15.00%–85.00% | 100.00% | 2.48% | 91.45% | 1.108 / 5.323 |
| low_contrast | 3 | 3 | 100.00% | 43.85%–100.00% | 100.00% | 0.79% | 100.00% | 1.187 / 2.873 |
| noise | 4 | 2 | 50.00% | 15.00%–85.00% | 100.00% | 3.50% | 96.67% | 1.397 / 1.933 |
| perspective | 3 | 3 | 100.00% | 43.85%–100.00% | 100.00% | 0.48% | 100.00% | 1.085 / 1.304 |
| rotation180 | 3 | 2 | 66.67% | 20.77%–93.85% | 100.00% | 4.03% | 93.88% | 1.627 / 3.773 |
| rotation270 | 4 | 3 | 75.00% | 30.06%–95.44% | 100.00% | 1.60% | 96.23% | 1.943 / 7.101 |
| rotation90 | 4 | 1 | 25.00% | 4.56%–69.94% | 100.00% | 6.48% | 95.18% | 1.963 / 7.170 |
| shadow | 4 | 3 | 75.00% | 30.06%–95.44% | 100.00% | 8.88% | 98.67% | 1.801 / 2.554 |
| skew-7 | 3 | 2 | 66.67% | 20.77%–93.85% | 100.00% | 17.47% | 85.33% | 1.610 / 3.393 |
| skew8 | 3 | 2 | 66.67% | 20.77%–93.85% | 100.00% | 7.45% | 96.08% | 1.654 / 1.880 |

## Scanned PDF ingestion and large-image check

Eight preselected held-out federal page images were embedded in image-only PDFs, then ingested through pdf.extract: 1/8 passes (12.50%; Wilson 2.24%–47.09%).
PDF availability 100.00%; p50/p95 4.294/6.274 seconds; CER 9.85%; critical recall 87.20%. This remains a substantial accuracy gap.
Separate latency-only stress check: 6/6 real training pages at exactly 2500 pixels on the long edge returned without error; p50/p95 3.767/5.614 seconds.

## Method and limitations

- Manifest v3 has 97 unique images: 41 full real-document-derived pages from six EPA/USGS/DOE federal PDFs and 56 synthetic printed spec sheets. Training is 49; held-out test is 48 (20 real, 28 synthetic). Real means rendered/degraded PDF pages, not physical camera scans.
- Source PDFs, full clean-layer truth, rendered pixels and model weights are SHA-256 pinned. Sources and public-domain attribution are in sources-v2.json. Only the allowed federal agency source pools were used.
- Body fonts include Arial, Times, Courier, Calibri, Verdana, Tahoma and Georgia down to 17 pixels (8.16 pt at 150 dpi). Profiles include all quarter-turn rotations, +8/-7 degree skew, blur, Gaussian noise, JPEG q30/q70, low contrast, shadows, perspective and combined degradation.
- An initial table-renderer bug put rules through the following row. It was corrected before any held-out OCR call. Manifest v3 fixes those pixels with unchanged text/splits. Early v2 experiments are provisional and must not be compared to final v3 results as an engine-only gain. Table-of-contents pages with fused leader/page-number text layers were excluded before tuning.
- The engine was frozen in engine-freeze-v3.json before either held-out ablation. No recognition code or threshold changed after scoring began. Training-only evidence is in train-final-v3.json. The core file hashes were rechecked afterward.
- Every output line comes verbatim from Windows OCR or the bundled RapidOCR pixel read. Selection uses numeric content detected by Windows, recognizer confidence >=0.98, and line coverage. No truth, dictionary repair, numeric edits, provider calls, or runtime weight downloads participate.
- Networking was blocked in-process before OCR imports by replacing socket connect/connect_ex/create_connection/getaddrinfo. The same block covered image scoring, PDF scoring and the 2500-pixel stress check.
- score.py implements NFKC/lowercase/edge-punctuation normalization, bag-of-words multiset F1, all exact whole critical tokens, rejection failure, CER and Wilson intervals. Critical selection conservatively includes every whole token containing a digit plus the locked fibre/unit lists, including document references/URLs with digits.
- There are related pages from the same six documents across splits. The sample is small, and its Wilson interval does not account for clustering by source document. No physical scans, handwriting or mixed-language accuracy claim is made. The independent evaluation pools were never accessed.
- Full-page exact critical-token fidelity is still poor, especially tiny standalone numerals, scientific notation, compound ranges and reference strings. Neither development rate supports a 95% product claim.

## Reproduction

```powershell
.venv/Scripts/python eval/ocr_dev/run_v2.py --split test --engine windows --out test-windows-v3.json
.venv/Scripts/python eval/ocr_dev/run_v2.py --split test --engine current --out test-final-v3.json
.venv/Scripts/python eval/ocr_dev/run_pdf_v3.py
.venv/Scripts/python eval/ocr_dev/stress_2500_v3.py
.venv/Scripts/python eval/ocr_dev/report_v3.py
```

The pinned corpus is the reproducible input; retain manifest-v3.json and its image files. generate_v2.py documents construction, and repair_tables_v3.py documents the pre-test correction. Historical easy-set results are retained solely as prior evidence.

## Final verification

Full suite: **530 passed**, one existing Starlette/httpx deprecation warning, 152.43 seconds. Log: [full-suite-final-v3.log](full-suite-final-v3.log). The lead updated three legacy photo tests outside the builder's ownership to select provider mode explicitly after the forbidden local-to-cloud printed-text fallback was removed.

```powershell
.venv/Scripts/python -m pytest -q -p no:cacheprovider --basetemp C:/Users/ds980_ugnlatu/AppData/Local/Temp/tt-ocr10-final-v3
```

`pip check` passed and owned-file `git diff --check` passed. No contracts, generated types or frontend files changed, so the conditional web build was not required. No git writes, paid/live provider calls, process stops or user-server port changes were performed. A fresh-clone install was not separately executed in this shared checkout.
