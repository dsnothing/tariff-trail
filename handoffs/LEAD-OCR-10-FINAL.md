# LEAD-OCR-10-FINAL: variant selection and shipped local OCR (L0 lead, Claude Opus 5.5, 2026-11-30)

**Status: 95% goal NOT met. Shipped: committed recognition path + reliability fixes (variant D). No RapidOCR.**
Metric (locked, unchanged): in-scope pass = word-bag F1>=0.95 AND every critical token exact AND not rejected. Availability is reported separately and is not quality.

| variant | v1 frozen (n=140) | v2 frozen (n=150) | DEV held-out (n=48) | v2 availability | v2 p95 |
|---|---|---|---|---|---|
| HEAD 9abe8b7 (Windows OCR) | 67 = 47.9% | 40 = 26.7% [20.2-34.3] | 21 | 95.6% (8 timeouts/180) | 12.0 s |
| r2 (3000px cap + RapidOCR reread) | 60 = 42.9% | 36 = 24.0% | 27 | 100% | 7.4 s |
| r3 (HEAD sizing + reread) | not run | 38 = 25.3% | 32 | 95.0% | 15.9 s |
| **D = HEAD recognition + reliability fixes** | = HEAD by construction | = HEAD by construction | 21 (identical per item to HEAD) | - | DEV p95 5.5 s |

- r2 vs HEAD paired: v1 lost 18 / gained 11; v2 lost 12 / gained 8 (McNemar p=0.50). r3 vs HEAD on v2: lost 6 / gained 4. No variant beat HEAD on either independent set, so none ships.
- Root cause (DEV only): r2's 3000px cap / 1500px upscale threshold lost small glyphs (g/m2, 223gsm); the reread's DEV gain (+11 at full size) is dev-overfit and did not transfer to v2.
- D: `_quality/_usable/_prepare` and the rotation/deskew/narrow block are byte-identical to HEAD (checked programmatically). Kept: bounded cancel + native-orphan retention + fail-fast at 3 orphans, deadline checks, en-* language fallback, safe `_version`, 90 s PDF budget, photo local-mode provider-text isolation. Removed: RapidOCR/onnxruntime code, pins and its test. README states the measured below-goal rates.
- Disclosures: v2 has now scored 3 engine variants (HEAD, r2, r3); the r3 run used v2 for selection, so v2 is no longer a pristine held-out set. The HEAD baseline on v2 ran from a detached worktree at 9abe8b7 with `--allow-uncommitted` because git flagged CRLF-only truth diffs; every data/truth file was sha-verified against manifest 0dcdb5e0 before scoring. No frozen labels, metrics or denominators changed.
- Verification: full suite 529 passed (530 minus the removed RapidOCR test), 1 pre-existing warning, 93 s, after the review fixes. DEV ablation evidence: eval/ocr_dev/ablation-final/. Sonnet review of D: handoffs/REVIEW-OCR-10-D.md (APPROVE-WITH-FIXES; fixed: stale CODEX-10 pointer, slot/worker leak if Thread.start fails, test one-tuples, README local-mode budget wording; accepted low: orphan cap is soft (up to 4 with 2 slots) and a never-completing native op still locks OCR until restart).
- Known limitations: real regulation/handbook pages and dense small tables fail critical-token exactness (v2 CFR 0/30); scanned-PDF e2e pages 2/22; about 4-5% of large images still time out at 30 s; Windows-only.
- Next lever (not attempted, needs a new spec): a better local recognizer validated on a FRESH v3 set; v1 and v2 are both now spent for selection.
