# OCR bench result: v2-engine-r3

Manifest sha256 `0dcdb5e025bf01abe131ad5451ae096304287432e607ef381a171f6c58a0c315`; repo HEAD `9abe8b7190`; network blocked in-process: True.

**In-scope pass rate: 38/150 = 25.3%** (Wilson 95%: 19.1% to 32.9%); point estimate >= 95%: False; CI lower bound >= 95%: False.
Claim holds only for this measured scope (printed English spec sheets and labels, real documents re-rendered and degraded in software, plus synthetic).

Components: F1>=0.95 54.7%; critical tokens exact 25.3%; not rejected 98.0%.
Sensitivity (secondary, not the claim): quotes/dashes folded 25.3%.

Secondary: CER mean 0.1961, median 0.0823; critical-token recall 0.8378; unreadable 0; engine errors 3.
Availability 0.95 (9 errors / 180 calls). Latency p50 5.798s, p95 15.865s.

## Breakdown

| group | key | n | pass | rate | Wilson 95% |
|---|---|---|---|---|---|
| source | real | 75 | 17 | 22.7% | 14.7% to 33.3% |
| source | synthetic | 75 | 21 | 28.0% | 19.1% to 39.0% |
| family | cbp | 9 | 7 | 77.8% | 45.3% to 93.7% |
| family | cfr | 30 | 0 | 0.0% | 0.0% to 11.3% |
| family | cpsc | 4 | 0 | 0.0% | 0.0% to 49.0% |
| family | hts | 11 | 8 | 72.7% | 43.4% to 90.2% |
| family | nist | 21 | 2 | 9.5% | 2.6% to 28.9% |
| family | synthetic | 75 | 21 | 28.0% | 19.1% to 39.0% |
| kind | carton_mark | 5 | 2 | 40.0% | 11.8% to 76.9% |
| kind | catalog_3col | 7 | 1 | 14.3% | 2.6% to 51.3% |
| kind | garment_label | 7 | 6 | 85.7% | 48.7% to 97.4% |
| kind | hangtag | 6 | 3 | 50.0% | 18.8% to 81.2% |
| kind | packing_list | 10 | 0 | 0.0% | 0.0% to 27.8% |
| kind | real_pdf_page | 75 | 17 | 22.7% | 14.7% to 33.3% |
| kind | shipping_label | 5 | 3 | 60.0% | 23.1% to 88.2% |
| kind | size_bom | 8 | 0 | 0.0% | 0.0% to 32.4% |
| kind | spec_table | 11 | 4 | 36.4% | 15.2% to 64.6% |
| kind | test_report | 8 | 0 | 0.0% | 0.0% to 32.4% |
| kind | two_column | 8 | 2 | 25.0% | 7.1% to 59.1% |
| profile | clean | 10 | 5 | 50.0% | 23.7% to 76.3% |
| profile | mild | 39 | 13 | 33.3% | 20.6% to 49.0% |
| profile | photo | 38 | 10 | 26.3% | 15.0% to 42.0% |
| profile | rough | 22 | 3 | 13.6% | 4.8% to 33.3% |
| profile | scan | 41 | 7 | 17.1% | 8.5% to 31.3% |
| degradation_flag | blur | 50 | 7 | 14.0% | 7.0% to 26.2% |
| degradation_flag | downscale | 30 | 10 | 33.3% | 19.2% to 51.2% |
| degradation_flag | jpeg | 133 | 31 | 23.3% | 16.9% to 31.2% |
| degradation_flag | lighting | 66 | 13 | 19.7% | 11.9% to 30.8% |
| degradation_flag | lowcontrast | 35 | 6 | 17.1% | 8.1% to 32.7% |
| degradation_flag | noise | 63 | 12 | 19.1% | 11.2% to 30.4% |
| degradation_flag | none | 9 | 5 | 55.6% | 26.7% to 81.1% |
| degradation_flag | perspective | 19 | 6 | 31.6% | 15.4% to 54.0% |
| degradation_flag | rot180 | 10 | 5 | 50.0% | 23.7% to 76.3% |
| degradation_flag | rot270 | 10 | 1 | 10.0% | 1.8% to 40.4% |
| degradation_flag | rot90 | 10 | 2 | 20.0% | 5.7% to 51.0% |
| degradation_flag | skew | 66 | 13 | 19.7% | 11.9% to 30.8% |
| source_x_rotation | real:rot | 14 | 2 | 14.3% | 4.0% to 39.9% |
| source_x_rotation | real:upright | 61 | 15 | 24.6% | 15.5% to 36.7% |
| source_x_rotation | synthetic:rot | 16 | 6 | 37.5% | 18.5% to 61.4% |
| source_x_rotation | synthetic:upright | 59 | 15 | 25.4% | 16.1% to 37.8% |

## Out of scope (separate)

Acceptable (rejected or no invented critical tokens): 9/24.

| category | behaviours |
|---|---|
| handwriting | {'rejected': 2, 'invented': 5, 'clean': 1} |
| illegible | {'clean': 1, 'error': 5} |
| non_english | {'clean': 3, 'invented': 4} |
| blank | {'rejected': 2, 'error': 1} |

## Scanned PDF end-to-end (through ingest, per page)

Pages passing: 2/22 (9.1%). Non-local OCR segments: 0.
