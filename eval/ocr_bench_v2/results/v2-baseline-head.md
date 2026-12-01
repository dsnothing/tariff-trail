# OCR bench result: v2-baseline-head

Manifest sha256 `0dcdb5e025bf01abe131ad5451ae096304287432e607ef381a171f6c58a0c315`; repo HEAD `9abe8b7190`; network blocked in-process: True.

**In-scope pass rate: 40/150 = 26.7%** (Wilson 95%: 20.2% to 34.3%); point estimate >= 95%: False; CI lower bound >= 95%: False.
Claim holds only for this measured scope (printed English spec sheets and labels, real documents re-rendered and degraded in software, plus synthetic).

Components: F1>=0.95 56.0%; critical tokens exact 26.7%; not rejected 99.3%.
Sensitivity (secondary, not the claim): quotes/dashes folded 26.7%.

Secondary: CER mean 0.1821, median 0.0689; critical-token recall 0.8309; unreadable 0; engine errors 1.
Availability 0.9556 (8 errors / 180 calls). Latency p50 3.027s, p95 11.994s.

## Breakdown

| group | key | n | pass | rate | Wilson 95% |
|---|---|---|---|---|---|
| source | real | 75 | 16 | 21.3% | 13.6% to 31.9% |
| source | synthetic | 75 | 24 | 32.0% | 22.5% to 43.2% |
| family | cbp | 9 | 6 | 66.7% | 35.4% to 87.9% |
| family | cfr | 30 | 0 | 0.0% | 0.0% to 11.3% |
| family | cpsc | 4 | 0 | 0.0% | 0.0% to 49.0% |
| family | hts | 11 | 8 | 72.7% | 43.4% to 90.2% |
| family | nist | 21 | 2 | 9.5% | 2.6% to 28.9% |
| family | synthetic | 75 | 24 | 32.0% | 22.5% to 43.2% |
| kind | carton_mark | 5 | 4 | 80.0% | 37.5% to 96.4% |
| kind | catalog_3col | 7 | 0 | 0.0% | 0.0% to 35.4% |
| kind | garment_label | 7 | 6 | 85.7% | 48.7% to 97.4% |
| kind | hangtag | 6 | 5 | 83.3% | 43.6% to 97.0% |
| kind | packing_list | 10 | 0 | 0.0% | 0.0% to 27.8% |
| kind | real_pdf_page | 75 | 16 | 21.3% | 13.6% to 31.9% |
| kind | shipping_label | 5 | 2 | 40.0% | 11.8% to 76.9% |
| kind | size_bom | 8 | 0 | 0.0% | 0.0% to 32.4% |
| kind | spec_table | 11 | 3 | 27.3% | 9.8% to 56.6% |
| kind | test_report | 8 | 0 | 0.0% | 0.0% to 32.4% |
| kind | two_column | 8 | 4 | 50.0% | 21.5% to 78.5% |
| profile | clean | 10 | 3 | 30.0% | 10.8% to 60.3% |
| profile | mild | 39 | 13 | 33.3% | 20.6% to 49.0% |
| profile | photo | 38 | 12 | 31.6% | 19.1% to 47.5% |
| profile | rough | 22 | 5 | 22.7% | 10.1% to 43.4% |
| profile | scan | 41 | 7 | 17.1% | 8.5% to 31.3% |
| degradation_flag | blur | 50 | 9 | 18.0% | 9.8% to 30.8% |
| degradation_flag | downscale | 30 | 11 | 36.7% | 21.9% to 54.5% |
| degradation_flag | jpeg | 133 | 35 | 26.3% | 19.6% to 34.4% |
| degradation_flag | lighting | 66 | 16 | 24.2% | 15.5% to 35.8% |
| degradation_flag | lowcontrast | 35 | 10 | 28.6% | 16.3% to 45.1% |
| degradation_flag | noise | 63 | 14 | 22.2% | 13.7% to 33.9% |
| degradation_flag | none | 9 | 3 | 33.3% | 12.1% to 64.6% |
| degradation_flag | perspective | 19 | 8 | 42.1% | 23.1% to 63.7% |
| degradation_flag | rot180 | 10 | 5 | 50.0% | 23.7% to 76.3% |
| degradation_flag | rot270 | 10 | 2 | 20.0% | 5.7% to 51.0% |
| degradation_flag | rot90 | 10 | 1 | 10.0% | 1.8% to 40.4% |
| degradation_flag | skew | 66 | 17 | 25.8% | 16.8% to 37.4% |
| source_x_rotation | real:rot | 14 | 2 | 14.3% | 4.0% to 39.9% |
| source_x_rotation | real:upright | 61 | 14 | 22.9% | 14.2% to 34.9% |
| source_x_rotation | synthetic:rot | 16 | 6 | 37.5% | 18.5% to 61.4% |
| source_x_rotation | synthetic:upright | 59 | 18 | 30.5% | 20.2% to 43.1% |

## Out of scope (separate)

Acceptable (rejected or no invented critical tokens): 8/24.

| category | behaviours |
|---|---|
| handwriting | {'rejected': 2, 'invented': 6} |
| illegible | {'error': 6} |
| non_english | {'clean': 4, 'invented': 3} |
| blank | {'rejected': 2, 'error': 1} |

## Scanned PDF end-to-end (through ingest, per page)

Pages passing: 2/22 (9.1%). Non-local OCR segments: 0.
