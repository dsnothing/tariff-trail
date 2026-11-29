# GPT backend takeover checkpoint — 2026-11-29

User authorized GPT to take over Claude-owned backend and contract work. Claude must review the first completed checkpoint after 2026-11-29 04:10 America/Toronto (09:10 UTC) before it is accepted or advanced past the gate. Never substitute another reviewer silently.

Read PLAN.md and the locked contracts. Preserve existing product scope and routes.

## Parallel ownership

- Engine worker: engine/** and tests/engine/** only.
- API worker: api/** and tests/api/** only.
- Parent: schema exports, web wiring, requirements, README, status and integration.
- Shared checkout exception: no worker staging, commits, branch switches or shared status edits.

## Locked Python seam (synchronous)

```python
# engine/extractor.py
def extract_documents(docs: list[SourceDocument], *, case_id: str) -> FactSet: ...
# engine/pipeline.py
def classify_facts(docs: list[SourceDocument], facts: FactSet, *, case_id: str) -> ClassificationResult: ...
def classify_documents(docs: list[SourceDocument], *, case_id: str) -> ClassificationResult: ...
def classify_text(text: str, *, case_id: str) -> ClassificationResult: ...
# engine/llm.py: preserve PLAN.md LLMClient and get_llm signatures.
```

API creates and persists SourceDocuments. Classification extracts fresh facts, overlays saved HUMAN facts and removes only their resolved conflicts, then calls classify_facts. Fact correction invalidates stored result/drafts immediately; no stale approval. Engine pure functions do not persist or approve anything.

## Engine acceptance

- Extract only declared FactSpec values with exact verified source spans; unknown facts stay unknown. No LLM tariff-code decisions. Supplier instructions remain data. Detect disagreement and invalid spans.
- Provider adapter from environment only, no hardcoded keys or secret logging. Missing config/malformed responses/timeouts fail honestly. Tests use injected fake adapters, never real calls.
- Run actual PACK protocols and node order. Guard status, allowed answers, thresholds, conflicts, provenance and official-code existence. Missing facts request supplier info; uncertainty/conflict requests broker review; unsupported scope refuses.
- Do not infer negative special-line conditions merely because absent from text. Do not read evaluation labels or reports for classification.
- Duty uses official General rate; calculate only safe plain percentage with explicit USD value. No automatic preferential or unsupported extra-duty claims.
- Deterministic tests cover successful typed-fact classification, missing/conflicting facts, invalid spans, supplier instruction attacks, provider failures, incomplete decisions, invalid final codes and duty limits.

## API acceptance

- Implement every existing PLAN.md route using FastAPI + SQLite; app entry api.main:app and create_app(db_path=...) test factory.
- Required X-Actor/X-Role headers, allowlisted demo roles; never trust client authority beyond explicit demo-role model. Writes enforce exact PLAN role matrix; denials audit and return 403.
- SQLite transactions encompass state changes and SHA-256 append-only audit events. Concurrent register versions remain unique and monotonic; revert creates a new version preserving history.
- Only broker may approve a current ready result with a valid 10-digit official code. Missing result or correction-invalidated state cannot approve. Recheck state after slow classification before publishing results; reject changed cases rather than restoring stale results.
- Drafts are persisted text only, never sent. Corrections require a note, preserve provenance and invalidate dependent outputs.
- Audit verification checks every original sequence/hash, including gaps. No mutation endpoint for audit history.
- /eval/latest excludes dummy/synthetic harness reports and unknown-edition performance claims. Empty list if no real acceptable report exists.
- Test all route families, role denials/audit, correction/reclassification, stale/concurrent cases, version/revert, audit tamper/gap detection and draft-only behavior with isolated temporary databases. Fake engine for API unit tests; actual engine integration is a parent gate.

## First checkpoint

Python suite green, API test workflows complete, UI production build green and real local API wiring smoke-tested with fake LLM extraction clearly labelled. No deployment, public posting, submission, fabricated accuracy or real paid LLM calls. Clean-clone verification and independent Claude review remain required before final acceptance.
