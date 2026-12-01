# RUBRIC-GATE-12-01: L6 independent rubric gate (Claude Sonnet 5.5, read-only, 2026-12-01)
Role: L6 independent reviewer (did not author docs). Skills: workforce protocol, farm WORKFLOW §2-4, file-based spot-check. Gaps: no benchmarks/live/servers/git run, so 529 tests and the video content are taken from handoffs, not re-run.
**Live status: PENDING.** `evidence/submission/live-final/HANDOFF.md` is absent (only `supplier-input.txt` exists). Scored on available evidence.

| Criterion | Score | Justification |
|---|---:|---|
| Fails honestly /25 | 24 | 3 expectation mismatches disclosed (TEST-CASES:39-49), 6/6 live 503s shown, OCR 95% miss + no accuracy claim, 4 held-out, woven abstains, no footwear. -1: "independent" v2 wording (below). |
| Shows the work /20 | 17 | Typed DECISION-MAP, ACCOUNTABILITY, 22-case table, 19-step timestamped video, hash-chained audit. Video is gitignored/local, not uploaded; repo URL absent. |
| Real task /25 | 18 | Real HTSUS task, official USITC table, 556 CBP dev cases. Capped by: only 4 held-out, woven holds 20/20, no footwear, ready cases are synthetic. |
| Works beyond the demo /30 | 16 | No live text extraction or OCR success ever; fresh-input behaviour proven only with SIMULATED EXTRACTION. Live success only for 2 photo reads (29 Nov). Credit for fail-safe on 503. |
| **Total** | **75/100** | **FAIL vs 85** (previous gate 72; +3) |

## Ranked blockers
1. No successful live text extraction on a fresh input. Fix: **live worker** (capped run in progress); cannot be fixed by docs. Provider 503 is outside our control.
2. Public repo URL, team names/eligibility, rule attestations are `[USER]` placeholders (SUBMISSION:122,128). Fix: **user**.
3. Video not uploaded; file is gitignored/local (video/README, evidence README:14). Fix: **user** (upload, signed-out check).
4. Thin real-world evidence: 4 held-out, woven 0/20, no footwear. Not fixable before deadline; keep disclosures. Fix: none (docs already honest).

## Spot-checks (all verified against files unless noted)
- 529 tests: stated consistently in SUBMISSION:113, TEST-CASES:83, README:18, LEAD-OCR:17 (530 minus removed RapidOCR test). Not re-run by me.
- OCR no-accuracy-claim: consistent in SUBMISSION:107, ACCOUNTABILITY:13-14, TEST-CASES:72-79. LEAD-OCR numbers internally consistent (67/140=47.9%, 40/150=26.7%).
- Video labelled simulation: SUBMISSION:69-72, TEST-CASES:9, video/README:6. 2:13 duration and 02:07 timestamps agree.
- 4 held-out: SUBMISSION:103, DECISION-MAP:54, data/REPORT.md. 1,792/1,605/422+134=556 match REPORT.md.
- Woven abstains 20/20: DECISION-MAP:50 matches handoffs/WOVEN-REVIEW.md:24 (13 coating, 4 mixed, 3 special fabric). Footwear absent: consistent everywhere.
- Case counts: 4+12+6=22; 9/12 failure matches; README:10 "16 simulated" agrees.

## Factual errors / overclaims (minor, none fatal)
- SUBMISSION:108 and TEST-CASES:75 call v1/v2 "frozen independent sets" but LEAD-OCR:16 admits v2 was used for variant selection and "is no longer a pristine held-out set". Add that caveat or say "frozen sets".
- SUBMISSION:137-139 "Each piece of work ... independent review by a different agent" is broader than the evidence (only some cards have review files). Soften to "most".
- SUBMISSION:68 heading "A recorded incorrect decision" is a scripted, simulated error (disclosed at :70-75); fine, but the judge-facing wording should keep "scripted".
- SUBMISSION:94 "Python 3.14" not verified by me.

## If live-final succeeds (not invented; estimate only)
- 3+ successful live extractions on fresh inputs, correct gates (e.g. hold/escalate on conflict, out-of-scope), no hand-picked retries: Works beyond demo 16 -> 22-24, Real task 18 -> 20-21, Shows 17 -> 18. Total ~82-86.
- Reaching >=85 likely also needs the user items (repo URL, uploaded video, team) landing before 03:30 ET, plus a clean signed-out check. Partial success (1-2 live reads) gives ~79-81; still FAIL.
- If live-final again returns only 503s: stays ~75; docs already disclose this correctly, no score loss for honesty.
