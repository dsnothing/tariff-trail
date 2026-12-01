# Wave 08 ingestion checkpoint — 2026-11-29 (Overseer Claude Opus 5.5)
- New inputs: product URL (SSRF-safe: public IPs only, pinned connect, re-validated redirects, 10 s total deadline, 2 MB cap), file upload (UTF-8 text, PDF text layer per page, scanned pages via provider OCR up to 5 pages, product photos via provider vision), original-file download.
- Provenance: per-page/segment kinds (text, ocr, visible_text, observation, limitation). Photo observations can only support visible facts; fibre, weight, value, origin abstain. Machine-read facts are capped at 0.75 so a broker must review. Fetched/OCR/photo text is untrusted and goes through the instruction detector.
- Tariff logic, gates, approvals, corrections, audit/revert and result identity unchanged; POST /cases is backward compatible; old stored cases load.
- UI: Paste text / Upload file / Product URL modes, provenance-aware source viewer, demo mode refuses PDF/photo/URL honestly.
- Verified: 476 Python tests; web build; 8 mock E2E + 3 real-API E2E (PDF provenance, blocked loopback URL) re-run by Overseer. Sonnet security review: 1 blocker + 6 should-fix found, all fixed, recheck accepted.
- Live (Google Gemini, user key via private secret file, never stored in repo): photo reading verified twice (gemini-3.5-flash, gemini-3.8-flash). Text extraction and OCR NOT yet verified live: provider returned 503 "high demand" / timeouts. OpenAI and Anthropic adapters not live-tested (no keys). See handoffs/LIVE-SMOKE-08.md.
- Configure: TT_LLM_PROVIDER, TT_LLM_MODEL, provider key env var, optional TT_VISION_MODEL, TT_LLM_TIMEOUT_S (vision can take 45-75 s).
- Unchanged limits: 4 held-out cases only; woven samples all abstain; footwear absent. No deployment or submission.
- Details: briefs/ingestion-08-plan.md, handoffs/{CODEX-08,ANTIGRAVITY-08,LIVE-SMOKE-08}.md, prior history in handoffs/CODEX-EXECUTION.md.

# Submission docs refresh — 2026-12-01 (Overseer Claude Opus 5.5)
- Per user steering, OCR pursuit stopped: no more OCR benchmarks; submission docs make no OCR accuracy claim and describe scanned OCR as experimental/optional with manual paste fallback. Benchmark records/failures kept untouched.
- Updated docs/submissions/{SUBMISSION,TEST-CASES,ACCOUNTABILITY}.md and evidence/submission/README.md: 529 tests, local Windows OCR + safety fixes, video labelled simulation, live-final run marked pending (Codex, evidence/submission/live-final/HANDOFF.md).
- Unchanged limits: 4 held-out cases, woven abstains, no footwear, team/repo URL [USER], no deployment or submission.
- Independent Sonnet rubric re-review: handoffs/RUBRIC-GATE-12-01.md.
