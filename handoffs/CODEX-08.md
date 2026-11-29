# CODEX-08 ingestion review-fix handoff
Role: L3 Codex; selected skill: karpathy-guidelines; capability gaps: no live provider key (fakes used).
engine/ingest/urlfetch.py: socket watchdog + read1 enforce total deadline; retry validated addresses; reject site-local IPv6.
URL fetching checks declared binary types against sniffed bytes and validates declared text charsets.
engine/ingest/document.py: declared-charset decoding and sanitized 422 conversion for unexpected parser failures.
engine/ingest/pdf.py: maximum 2000px rendering, 8000 OCR tokens, per-page text cap, accurate empty-OCR limitations.
engine/ingest/photo.py: explicit 3000-token budget.
engine/provenance.py: discard unsupported observation sources while retaining valid mixed-source facts and confidence cap.
api/main.py: ingestion validation/body-limit auditing requires valid demo headers and scopes to file/url endpoints.
engine/llm.py: Overseer timeout_s()/TT_LLM_TIMEOUT_S retained unchanged by this fix pass.
tests/test_ingestion08.py: real local-socket deadlines; render/tokens; provenance; parser/audit; charset/sniff/download regressions.
Regression reproduction: removing fixes yielded 7 failures (headers, body, render/tokens, empty OCR, provenance, parsing, audit).
Verification: full pytest -q -p no:cacheprovider, external --basetemp: 476 passed, 1 dependency warning (56.56s).
Contract deltas: none. No live calls, staging, commits, application servers, default database or frontend edits.
Risks: provider accuracy/model access still require Overseer live smoke; existing dependency deprecation warning.
