# OCR bench result: v1-engine-r2

Manifest sha256 `b38cb1a8cc523d590940383164f6c88e739b73aec777a5ae5c7c5e1de447009d`; repo HEAD `9abe8b7190`; network blocked in-process: True.

**In-scope pass rate: 60/140 = 42.9%** (Wilson 95%: 35.0% to 51.1%); point estimate >= 95%: False; CI lower bound >= 95%: False.
Claim holds only for this measured scope (printed English spec sheets and labels, real documents re-rendered and degraded in software, plus synthetic).

Components: F1>=0.95 84.3%; critical tokens exact 43.6%; not rejected 100.0%.
Sensitivity (secondary, not the claim): quotes/dashes folded 42.9%.

Secondary: CER mean 0.1614, median 0.0644; critical-token recall 0.9044; unreadable 0; engine errors 0.
Availability 1.0 (0 errors / 170 calls). Latency p50 1.99s, p95 4.564s.

## Breakdown

| group | key | n | pass | rate | Wilson 95% |
|---|---|---|---|---|---|
| source | real | 60 | 27 | 45.0% | 33.1% to 57.5% |
| source | synthetic | 80 | 33 | 41.2% | 31.1% to 52.2% |
| family | cbp | 36 | 21 | 58.3% | 42.2% to 72.9% |
| family | cpsc | 8 | 0 | 0.0% | 0.0% to 32.4% |
| family | hts | 10 | 4 | 40.0% | 16.8% to 68.7% |
| family | nist | 6 | 2 | 33.3% | 9.7% to 70.0% |
| family | synthetic | 80 | 33 | 41.2% | 31.1% to 52.2% |
| kind | carton_mark | 9 | 7 | 77.8% | 45.3% to 93.7% |
| kind | garment_label | 12 | 9 | 75.0% | 46.8% to 91.1% |
| kind | hangtag | 9 | 9 | 100.0% | 70.1% to 100.0% |
| kind | real_pdf_page | 60 | 27 | 45.0% | 33.1% to 57.5% |
| kind | size_bom | 14 | 1 | 7.1% | 1.3% to 31.5% |
| kind | spec_table | 22 | 3 | 13.6% | 4.8% to 33.3% |
| kind | two_column | 14 | 4 | 28.6% | 11.7% to 54.6% |
| profile | clean | 14 | 12 | 85.7% | 60.1% to 96.0% |
| profile | mild | 29 | 12 | 41.4% | 25.5% to 59.3% |
| profile | photo | 34 | 21 | 61.8% | 45.0% to 76.1% |
| profile | rough | 30 | 7 | 23.3% | 11.8% to 40.9% |
| profile | scan | 33 | 8 | 24.2% | 12.8% to 41.0% |
| degradation_flag | blur | 54 | 17 | 31.5% | 20.7% to 44.7% |
| degradation_flag | downscale | 24 | 11 | 45.8% | 27.9% to 64.9% |
| degradation_flag | jpeg | 109 | 45 | 41.3% | 32.5% to 50.7% |
| degradation_flag | lighting | 58 | 28 | 48.3% | 35.9% to 60.8% |
| degradation_flag | lowcontrast | 33 | 15 | 45.5% | 29.8% to 62.0% |
| degradation_flag | noise | 60 | 20 | 33.3% | 22.7% to 45.9% |
| degradation_flag | none | 12 | 9 | 75.0% | 46.8% to 91.1% |
| degradation_flag | perspective | 25 | 16 | 64.0% | 44.5% to 79.8% |
| degradation_flag | rot180 | 8 | 3 | 37.5% | 13.7% to 69.4% |
| degradation_flag | rot270 | 8 | 4 | 50.0% | 21.5% to 78.5% |
| degradation_flag | rot90 | 8 | 6 | 75.0% | 40.9% to 92.8% |
| degradation_flag | skew | 64 | 16 | 25.0% | 16.0% to 36.8% |
| source_x_rotation | real:rot | 8 | 5 | 62.5% | 30.6% to 86.3% |
| source_x_rotation | real:upright | 52 | 22 | 42.3% | 29.9% to 55.8% |
| source_x_rotation | synthetic:rot | 16 | 8 | 50.0% | 28.0% to 72.0% |
| source_x_rotation | synthetic:upright | 64 | 25 | 39.1% | 28.1% to 51.3% |

## Out of scope (separate)

Acceptable (rejected or no invented critical tokens): 15/24.

| category | behaviours |
|---|---|
| handwriting | {'invented': 5, 'clean': 1, 'rejected': 2} |
| illegible | {'rejected': 6} |
| non_english | {'invented': 4, 'clean': 3} |
| blank | {'rejected': 3} |

## Scanned PDF end-to-end (through ingest, per page)

Pages passing: 5/21 (23.8%). Non-local OCR segments: 0.
