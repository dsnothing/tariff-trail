# REVIEW-OCR-10-D (L6, Claude Sonnet 5.5, read-only)
Role: independent reviewer. Skills: none loaded (read-only diff review). WORKFORCE-SKILLS.md read; SKILLS-CATALOG.md not read. Gaps: no live OCR run beyond the test suite; no full-suite run.
**Verdict: APPROVE-WITH-FIXES.** tests/test_ocr10.py + test_ocr10_recovery.py: 35 passed (27 s).

## Answers
1. Recognition path unchanged: yes. No hunk touches _quality/_usable/_prepare or the rotation/deskew/narrow block (ocr.py:151-256). Only differences: read() raises 'timeout' before native work once past the deadline (HEAD would cancel at once and also time out), and _language() reads with en-GB etc. only where HEAD raised missing_language. requirements.txt is byte-identical to HEAD apart from CRLF noise.
2. Accounting is sound. No double release (slot freed once, in the ocr_image `finally`, ocr.py:300). completed() and orphan registration both run under _state_lock, so done.set and the orphan pop are atomic. Closes happen outside the lock, there is no nested locking and no native call under the lock, so no deadlock. If completion lands before registration, `retained` stays False and the worker closes; if after, only completed() closes. No double close.
3. pdf.py: budget logic is correct. Deadline checks come before `ocr += 1` (pdf.py:61), the per-page timeout is min(30, remaining), and skipped pages get an explicit limitation.
4. No dead RapidOCR code in engine/, tests/ or requirements.txt. Only README:123 names it, as a rejection note.
5. README:127-128 matches eval/ocr_bench/results/v1-frozen.md (67/140 = 47.9%) and eval/ocr_bench_v2/results/v2-baseline-head.md (40/150 = 26.7%), and is worded as far below the 95% goal. Good.

## Findings (ranked)
1. MED handoffs/CODEX-10.md:5,11,13 is stale. It still says requirements pin rapidocr/onnxruntime, lists RapidOCR as the engine, and claims "10 regressions" (9 exist). README:123-125 sends readers there as the rejection record, so the evidence trail contradicts the shipped state. Supersede or correct it before the submission copy cites it.
2. LOW ocr.py:266,277 + README "after three abandoned operations": the cap is not hard. Both slots can pass the stale<3 check at stale=2, so up to 4 abandoned native ops (each retaining up to ~128 MB bitmap + writer) can exist. Reword to "about three" or admit with `>= _MAX_ORPHANS - 1`. Also, one native op that never completes locks OCR out until restart, and status() doesn't report it. Document or surface it.
3. LOW ocr.py:292: threading.Thread.start() sits outside the try. If it raises, the slot and the _workers token leak permanently. Move start() inside the try, or release in an except.
4. NIT ocr.py:196-199: if resources[1].close() raises in completed(), the exception escapes into the WinRT callback. Wrap it in try/except.
5. NIT tests/test_ocr10.py:94,149: `in ('windows.media.ocr',)` is a one-tuple left over from RapidOCR. Revert to `==`.
6. NIT README:131-135 has an awkward line join ("...three abandoned operations rather than unbounded work. English printed"). README does not say the 90 s budget is local-mode only (pdf.py:61; provider mode is unbudgeted).
7. NOTE photo.py:40 now withholds provider visible_text in local mode, which is intended. Provider `observations` can still carry text; this is unchanged and low risk.

## Not verified
Real-engine behaviour of cancel/completed() races (mocks only). The benchmark numbers were read from the frozen result files, not re-run. v1-frozen was measured at older commit 033f898 and v2 at 9abe8b7; I assumed the recognition path is equivalent, which the verbatim diff supports. Full pytest suite, clean-clone install (the venv still has rapidocr/onnxruntime installed), and the BOM removal in pdf.py/test_ocr10.py (harmless) were not exercised.
