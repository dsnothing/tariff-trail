# OCR bench result: v1-frozen

Manifest sha256 `b38cb1a8cc523d590940383164f6c88e739b73aec777a5ae5c7c5e1de447009d`; repo HEAD `033f8984dd`; network blocked in-process: True.

**In-scope pass rate: 67/140 = 47.9%** (Wilson 95%: 39.8% to 56.1%); point estimate >= 95%: False; CI lower bound >= 95%: False.
Claim holds only for this measured scope (printed English spec sheets and labels, real documents re-rendered and degraded in software, plus synthetic).

Components: F1>=0.95 88.6%; critical tokens exact 47.9%; not rejected 98.6%.
Sensitivity (secondary, not the claim): quotes/dashes folded 47.9%.

Secondary: CER mean 0.1582, median 0.0503; critical-token recall 0.9028; unreadable 0; engine errors 2.
Availability 0.9471 (9 errors / 170 calls). Latency p50 3.279s, p95 11.55s.

## Breakdown

| group | key | n | pass | rate | Wilson 95% |
|---|---|---|---|---|---|
| source | real | 60 | 26 | 43.3% | 31.6% to 55.9% |
| source | synthetic | 80 | 41 | 51.2% | 40.5% to 61.9% |
| family | cbp | 36 | 19 | 52.8% | 37.0% to 68.0% |
| family | cpsc | 8 | 0 | 0.0% | 0.0% to 32.4% |
| family | hts | 10 | 4 | 40.0% | 16.8% to 68.7% |
| family | nist | 6 | 3 | 50.0% | 18.8% to 81.2% |
| family | synthetic | 80 | 41 | 51.2% | 40.5% to 61.9% |
| kind | carton_mark | 9 | 8 | 88.9% | 56.5% to 98.0% |
| kind | garment_label | 12 | 9 | 75.0% | 46.8% to 91.1% |
| kind | hangtag | 9 | 8 | 88.9% | 56.5% to 98.0% |
| kind | real_pdf_page | 60 | 26 | 43.3% | 31.6% to 55.9% |
| kind | size_bom | 14 | 3 | 21.4% | 7.6% to 47.6% |
| kind | spec_table | 22 | 5 | 22.7% | 10.1% to 43.4% |
| kind | two_column | 14 | 8 | 57.1% | 32.6% to 78.6% |
| profile | clean | 14 | 11 | 78.6% | 52.4% to 92.4% |
| profile | mild | 29 | 13 | 44.8% | 28.4% to 62.5% |
| profile | photo | 34 | 21 | 61.8% | 45.0% to 76.1% |
| profile | rough | 30 | 11 | 36.7% | 21.9% to 54.5% |
| profile | scan | 33 | 11 | 33.3% | 19.8% to 50.4% |
| degradation_flag | blur | 54 | 22 | 40.7% | 28.7% to 54.0% |
| degradation_flag | downscale | 24 | 13 | 54.2% | 35.1% to 72.1% |
| degradation_flag | jpeg | 109 | 49 | 45.0% | 35.9% to 54.3% |
| degradation_flag | lighting | 58 | 34 | 58.6% | 45.8% to 70.4% |
| degradation_flag | lowcontrast | 33 | 16 | 48.5% | 32.5% to 64.8% |
| degradation_flag | noise | 60 | 25 | 41.7% | 30.1% to 54.3% |
| degradation_flag | none | 12 | 10 | 83.3% | 55.2% to 95.3% |
| degradation_flag | perspective | 25 | 17 | 68.0% | 48.4% to 82.8% |
| degradation_flag | rot180 | 8 | 3 | 37.5% | 13.7% to 69.4% |
| degradation_flag | rot270 | 8 | 4 | 50.0% | 21.5% to 78.5% |
| degradation_flag | rot90 | 8 | 4 | 50.0% | 21.5% to 78.5% |
| degradation_flag | skew | 64 | 26 | 40.6% | 29.5% to 52.8% |
| source_x_rotation | real:rot | 8 | 4 | 50.0% | 21.5% to 78.5% |
| source_x_rotation | real:upright | 52 | 22 | 42.3% | 29.9% to 55.8% |
| source_x_rotation | synthetic:rot | 16 | 7 | 43.8% | 23.1% to 66.8% |
| source_x_rotation | synthetic:upright | 64 | 34 | 53.1% | 41.1% to 64.8% |

## Out of scope (separate)

Acceptable (rejected or no invented critical tokens): 10/24.

| category | behaviours |
|---|---|
| handwriting | {'invented': 5, 'clean': 1, 'rejected': 2} |
| illegible | {'error': 6} |
| non_english | {'clean': 5, 'invented': 2} |
| blank | {'rejected': 2, 'error': 1} |

## Scanned PDF end-to-end (through ingest, per page)

Pages passing: 8/21 (38.1%). Non-local OCR segments: 0.
