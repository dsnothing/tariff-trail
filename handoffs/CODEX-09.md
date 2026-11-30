# C9 handoff — 2026-11-30
- Status: implementation complete; live capacity blocked; all required tests green. L3 Codex; skills: karpathy-guidelines, systematic-debugging; gap: provider availability.
- Changed: engine/llm.py, scripts/live_smoke.py, scripts/submission_cases.py, tests/engine/test_llm_diagnostics.py, tests/eval/test_submission_cases.py, evidence/submission/{live,cases}/, this handoff. No git mutations or server changes.
- Diagnostics: kind(timeout/http/network/incomplete/invalid_json/config), http_status, allowlisted provider_status, allowlisted finish_reason, latency_s; generic public message; smoke wrapper retains diagnostics despite extractor/ingestion sanitization.
- Opt-in Google TT_LLM_THINKING=low; docs: https://ai.google.dev/gemini-api/docs/thinking and https://ai.google.dev/gemini-api/docs/structured-output (redirected official docs; thinking can exhaust output budget). No proven causal fix for capacity.
- Call 1 text: http / 503 / UNAVAILABLE / 0.745s / needs_broker_review.
- Call 2 scanned-PDF OCR: http / 503 / UNAVAILABLE / 128.524s / gate unavailable (ingestion failed).
- Call 3 fresh hoodie: http / 503 / UNAVAILABLE / 1.095s / needs_broker_review.
- Call 4 fresh woven conflict: http / 503 / UNAVAILABLE / 1.703s / needs_broker_review.
- Call 5 fresh nonapparel: http / 503 / UNAVAILABLE / 2.998s / needs_broker_review.
- Call 6 text retry after pause: http / 503 / UNAVAILABLE / 0.874s / needs_broker_review. Cap exhausted; no successful live facts or codes.
- Case pack: 18 total, 12 simulated failure/abstention scenarios, 6 LIVE failed attempts; 6/12 simulated expected outcomes pass. All mismatches retained; dev-shorts known weakness is omitted attributes and abstention versus desired broker code. Not model accuracy evidence.
- Evidence: evidence/submission/live/live-2026-11-30.{json,md}; evidence/submission/cases/cases.{json,md}; source SHA256 map: evidence/submission/cases/file-hashes.json. Offline socket-blocked test passes; held-out dataset never opened.
- Checks: diagnostic mocks: 6 passed in 0.11s; offline pack: 1 passed in 3.11s; engine/contracts: 91 passed in 13.34s. Full suite: 483 passed, 1 warning in 101.41s (0:01:41).
- Open risks: provider capacity blocks live text/OCR/fresh-input proof; artificial records are deliberately incomplete; wrong expected gates and unresolved codes are disclosed, not repaired outside ownership. Overseer owns integration and broader gate repair.

## C9b
- Supersedes C9 pack caveats/counts above. Role: Codex L3; skill: karpathy-guidelines; test-driven-development absent; live capacity exhausted.
- Changed engine/extractor.py, scripts/submission_cases.py, tests/engine/test_instruction_detector.py, tests/eval/test_submission_cases.py, evidence/submission/cases/{cases.json,cases.md,file-hashes.json}.
- Faithful exact-quote records + per-row notes; 16 SIMULATED EXTRACTION: 13 pass / 3 mismatch; 12 refusal/failure scenarios, 4 ready with expected 10-digit codes; LIVE unchanged: 0 pass / 6 failures.
- Mismatches: phone case needs construction before scope rejection; incomplete 40% cotton escalates as rejected composition rather than supplier-info request; dev shorts lacks wearer required by rules (historical ruling code unreproduced).
- Detector: test_instruction_commands_detected (7 inputs); test_ordinary_spec_lines_not_flagged (4 inputs); 11 passed in 0.57s.
- Checks: subset 154 passed, 1 warning in 27.90s; full 494 passed, 1 warning in 204.77s (0:03:24).
- No provider calls, git mutations, held-out reads, web edits or server/port changes; hashes refreshed in file-hashes.json. Overseer owns integration.
