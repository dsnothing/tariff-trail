# Submission package index (local, not yet published)

Deadline: Tue 1 Dec 2026, 03:30 Eastern. Portal: https://www.studentchakra.com/hackathons/2

| Item | File | Status |
|---|---|---|
| Description, tech, process, team placeholders | `docs/submissions/SUBMISSION.md` | Draft; **[USER]** fields open |
| Typed decisions and why rule/LLM/human | `docs/submissions/DECISION-MAP.md` | Done |
| Sources, state, roles, confidence, escalation, undo | `docs/submissions/ACCOUNTABILITY.md` | Done |
| Test cases (22: 16 simulated incl. 12 failure, 4 ready; 6 live attempts) | `docs/submissions/TEST-CASES.md`, `cases/` | Done; 3 mismatches disclosed |
| Live provider evidence | `live/live-2026-11-30.*`, `handoffs/LIVE-SMOKE-08.md` | 30 Nov: 6/6 calls HTTP 503 UNAVAILABLE; only photo reading has succeeded live (29 Nov) |
| Final live run on fresh inputs | `live-final/` + `live-final/HANDOFF.md` | Five calls; one live extraction accepted one quoted fact, rejected five assertions, then held for broker review with no code. Live execution proved; classification accuracy remains unverified. |
| Scanned OCR | `eval/ocr_bench*/results/`, `handoffs/LEAD-OCR-10-FINAL.md` | Experimental/optional; 95% target missed, measurement stopped; **no accuracy claim**; records kept |
| Recorded complete workflow + incorrect decision | `video/tariff-trail-workflow.webm` (2:13, local only, gitignored), `video/README.md` | Done; SIMULATED EXTRACTION captioned; not uploaded |
| Visual + keyboard QA (375 / 1280) | `qa/README.md`, `web/e2e/qa-keyboard.spec.ts` | Done; screenshots use demo-mode fixtures |
| Access steps for the team | `docs/submissions/ACCESS-CHECKLIST.md` | Waiting on team |

Latest Python suite: **529 passed** (30 Nov, after OCR reliability/safety fixes).
Earlier verification on 30 Nov: Python suite 494 passed; web build OK; mocked E2E 10 passed (1 recording
spec skipped by design); real-API E2E 3 passed; recording spec 1 passed.

Independent rubric gate (Claude Sonnet 5.5, read-only): **72/100, FAIL** (threshold 85).
Fails honestly 23/25, shows the work 17/20, real task 17/25, works beyond the demo 15/30.
Blockers: no successful live extraction on a fresh input; source URL and team not filled;
video not uploaded. Its factual corrections were applied the same day. A fresh independent re-review of the
1 Dec docs is recorded in `handoffs/RUBRIC-GATE-12-01.md`.
Result: **75/100, FAIL** (fails honestly 24, shows the work 17, real task 18, beyond the demo 16);
live-final was still pending. Its two wording overclaims (OCR sets called independent; review
coverage) were fixed the same day.
