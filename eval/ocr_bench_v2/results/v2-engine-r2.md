# OCR bench result: v2-engine-r2

Manifest sha256 `0dcdb5e025bf01abe131ad5451ae096304287432e607ef381a171f6c58a0c315`; repo HEAD `9abe8b7190`; network blocked in-process: True.

**In-scope pass rate: 36/150 = 24.0%** (Wilson 95%: 17.9% to 31.4%); point estimate >= 95%: False; CI lower bound >= 95%: False.
Claim holds only for this measured scope (printed English spec sheets and labels, real documents re-rendered and degraded in software, plus synthetic).

Components: F1>=0.95 54.0%; critical tokens exact 24.0%; not rejected 100.0%.
Sensitivity (secondary, not the claim): quotes/dashes folded 24.0%.

Secondary: CER mean 0.194, median 0.0754; critical-token recall 0.8409; unreadable 0; engine errors 0.
Availability 1.0 (0 errors / 180 calls). Latency p50 2.595s, p95 7.412s.

## Breakdown

| group | key | n | pass | rate | Wilson 95% |
|---|---|---|---|---|---|
| source | real | 75 | 16 | 21.3% | 13.6% to 31.9% |
| source | synthetic | 75 | 20 | 26.7% | 18.0% to 37.6% |
| family | cbp | 9 | 6 | 66.7% | 35.4% to 87.9% |
| family | cfr | 30 | 0 | 0.0% | 0.0% to 11.3% |
| family | cpsc | 4 | 0 | 0.0% | 0.0% to 49.0% |
| family | hts | 11 | 8 | 72.7% | 43.4% to 90.2% |
| family | nist | 21 | 2 | 9.5% | 2.6% to 28.9% |
| family | synthetic | 75 | 20 | 26.7% | 18.0% to 37.6% |
| kind | carton_mark | 5 | 2 | 40.0% | 11.8% to 76.9% |
| kind | catalog_3col | 7 | 1 | 14.3% | 2.6% to 51.3% |
| kind | garment_label | 7 | 5 | 71.4% | 35.9% to 91.8% |
| kind | hangtag | 6 | 3 | 50.0% | 18.8% to 81.2% |
| kind | packing_list | 10 | 1 | 10.0% | 1.8% to 40.4% |
| kind | real_pdf_page | 75 | 16 | 21.3% | 13.6% to 31.9% |
| kind | shipping_label | 5 | 3 | 60.0% | 23.1% to 88.2% |
| kind | size_bom | 8 | 0 | 0.0% | 0.0% to 32.4% |
| kind | spec_table | 11 | 3 | 27.3% | 9.8% to 56.6% |
| kind | test_report | 8 | 0 | 0.0% | 0.0% to 32.4% |
| kind | two_column | 8 | 2 | 25.0% | 7.1% to 59.1% |
| profile | clean | 10 | 5 | 50.0% | 23.7% to 76.3% |
| profile | mild | 39 | 13 | 33.3% | 20.6% to 49.0% |
| profile | photo | 38 | 9 | 23.7% | 13.0% to 39.2% |
| profile | rough | 22 | 3 | 13.6% | 4.8% to 33.3% |
| profile | scan | 41 | 6 | 14.6% | 6.9% to 28.4% |
| degradation_flag | blur | 50 | 8 | 16.0% | 8.3% to 28.5% |
| degradation_flag | downscale | 30 | 8 | 26.7% | 14.2% to 44.5% |
| degradation_flag | jpeg | 133 | 30 | 22.6% | 16.3% to 30.4% |
| degradation_flag | lighting | 66 | 15 | 22.7% | 14.3% to 34.2% |
| degradation_flag | lowcontrast | 35 | 7 | 20.0% | 10.0% to 35.9% |
| degradation_flag | noise | 63 | 9 | 14.3% | 7.7% to 25.0% |
| degradation_flag | none | 9 | 4 | 44.4% | 18.9% to 73.3% |
| degradation_flag | perspective | 19 | 4 | 21.1% | 8.5% to 43.3% |
| degradation_flag | rot180 | 10 | 5 | 50.0% | 23.7% to 76.3% |
| degradation_flag | rot270 | 10 | 2 | 20.0% | 5.7% to 51.0% |
| degradation_flag | rot90 | 10 | 1 | 10.0% | 1.8% to 40.4% |
| degradation_flag | skew | 66 | 11 | 16.7% | 9.6% to 27.4% |
| source_x_rotation | real:rot | 14 | 2 | 14.3% | 4.0% to 39.9% |
| source_x_rotation | real:upright | 61 | 14 | 22.9% | 14.2% to 34.9% |
| source_x_rotation | synthetic:rot | 16 | 6 | 37.5% | 18.5% to 61.4% |
| source_x_rotation | synthetic:upright | 59 | 14 | 23.7% | 14.7% to 36.0% |

## Out of scope (separate)

Acceptable (rejected or no invented critical tokens): 15/24.

| category | behaviours |
|---|---|
| handwriting | {'rejected': 2, 'invented': 5, 'clean': 1} |
| illegible | {'rejected': 6} |
| non_english | {'clean': 3, 'invented': 4} |
| blank | {'rejected': 3} |

## Scanned PDF end-to-end (through ingest, per page)

Pages passing: 2/22 (9.1%). Non-local OCR segments: 0.
