# Data quality report

Role: Codex data engineer. Skills: karpathy-guidelines, analyze-data-quality.
Gap: CROSS search requires manual access; no search API was called. Shared data-skill references are absent.

## Snapshot and filtering

Tariff edition: verified content-addressed snapshot of tracked chapters 61/62/64 (see data/raw/hts/manifest.json); the export's named release is unverified. Legal notes: 2026 HTS Revision 23.
Raw downloaded files in this snapshot: 1792. Parsed: 1605.
Multi-item among parsed records: 778.
Parsed date range: 1988-11-18 through 2026-10-14.

Parser drops (one first-failure reason per ruling):
- insufficient_facts: 118
- invalid_raw_json: 1
- no_facts_boundary: 13
- not_classification: 2
- residual_leakage: 53

Evaluation drops (one first-failure reason per parsed ruling):
- code_not_current: 232
- duplicate_input: 1
- multi_item: 778
- not_ten_digits: 34

## Accepted cases

| Pack | Dev | Test |
|---|---:|---:|
| apparel_knit_61 | 422 | 1 |
| apparel_woven_62 | 134 | 3 |
| footwear_64 | 0 | 0 |

Accepted date range: 1989-11-22 through 2025-12-18.
Test means ruling date on or after 2025-01-01. No held-out examples or labels are shown here.

## Five reproducible random development inputs

### cbp_N317525

Style Scout Traverse is a men’s hip-length jacket constructed from a laminated fabric consisting of an outer layer of 95% polyester, 5% spandex woven fabric, a middle layer of plastic film, and an inner layer of 100% polyester, knit fleece fabric. The outer surface of the fabric has been treated with a durable water repellent. In addition, the garment is partially lined in the inside with 89% nylon, 11% spandex knit mesh. In email correspondence with this office dated February 11, 2021, you stated the fleece is of knit pile construction. The garment features a full front opening with a zipper closure that extends to the top of a stand-up collar, an inner storm flap, and zippered pockets below the waist. It also includes a zippered chest vent, a hem which is threaded with a drawcord fitted with locks for tightening around the body, and long zip-off sleeves with hook and loop tabs for tightening around the wrists. The sleeves can be stored in a zippered pocket located on the back of the garment.

### cbp_N204924

The submitted sample is a woman’s babydoll camisole (PID 00285485) and matching thong style panty (PID 00285483) sleep set. The camisole is constructed from 84 percent nylon and 16 percent spandex mesh knit fabric. The top extends below the waist. It features adjustable, elasticized narrow straps; a V shaped neckline in front with a textile bow in the center; an empire waistline; an elasticized straight back; and a hemmed bottom. The panty is constructed from 94 percent nylon and 6 percent spandex mesh knit fabric. It features a small satin bow sewn onto the top front center panel; and elasticized, scalloped trim finishing the leg openings and the waistband.

### cbp_N245615

Style 13-0576 is a woman’s jacket which you have indicated is constructed of a 100% polyester woven fabric bonded to a 100% polyester knitted fabric. In order to classify this sample we sent it to the U.S. Customs and Border Protection Laboratory to verify its construction. On 11/8/2013 the laboratory issued its report. The laboratory has determined the garment is composed of an outer woven fabric bonded to a weft knit pile fabric. The jacket features a full front opening with a zipper closure through the collar, vertical zippered pockets at the waist area, a breast pocket with a zipper closure, long sleeves with velcro adjusters at the cuffs, the words “Blue Mountain” embroidered on the wearer’s upper right front panel, the word “Spyder” embroidered on the wearer’s lower right front panel, an embroidered “spyder” on the lower rear panel, and a hemmed bottom with a drawcord and cord locks. The jacket extends from the shoulders to below the waist.

### cbp_N279035

The sample submitted, Style SHR-DWWS02, is men’s shirt. The garment is composed of 20% oxidized polyacrylonitrile, 10% P-Aramid, 35% rayon, 35% modacrylic woven fabric. The garment features long sleeves with button closure at the cuffs, left over right closure secured with buttons and two front pockets with flaps and button closures. The shirt is designed and constructed to protect persons from electric hazrds and serve as personal protection equipment. The garment is designed to perform to very specific industrial demands and are accurately matched to the wearer’s potential hazardous threat. The garment is protective apparel worn solely on the job and have no practical application as street or casual wear. The men’s shirt is clearly a protective garment.

### cbp_N269976

Style 1892 is a woman’s shirt constructed from two different fabrics. The center back panel is constructed from 79% polyamide and 21% spandex mesh knit fabric. The balance of the garment is constructed from 89% polyamide and 11% spandex knit fabric. The garment features a stand up collar, a partial opening with a zipper closure at the left shoulder, long sleeves with thumb-hole knit cuffs, and a hemmed bottom. The garment extends below the waist and has at least 10 or more stitches per linear centimeter measured in both directions.

## Limitations

Held-out set size: 4. This small time-based sample cannot support strong accuracy or calibration claims.
The supplied ruling IDs are an apparel search sample, not a representative sample of all imports. No footwear IDs were supplied.
Single-item detection uses code count, style identifiers, plural styles, repeated answer clauses and explicit plural counts; this conservative heuristic can still miss an implicit multi-product description.
Legal/answer cues truncate facts at the preceding sentence boundary. This may discard useful facts and does not prove semantic absence of every indirect hint.
The automated full-set leakage check rejects tariff-shaped chapter 50-65 numbers and legal answer words. Numeric product identifiers that resemble headings are conservatively excluded.
Revoked/modified rulings are excluded when the downloaded metadata flags them. Current-code existence does not establish that historical labels remain legally correct.
The downloader resumes once with its original 1.5-second delay and five-error stop. Re-run parsing/build after it stops to refresh this snapshot.

## Reproduce

```
python -m data.scripts.parse_rulings
python -m data.scripts.build_eval_cases
python -m pytest tests/test_contracts.py tests/data -q
```
