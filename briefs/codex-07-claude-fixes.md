# Close Claude checkpoint findings — 2026-11-29

Read handoffs/CLAUDE-CHECKPOINT-2026-11-29.md. Final acceptance remains blocked until reproduced findings are fixed and verified. User authorized GPT takeover; preserve original product scope.

## Disjoint ownership

- Data/eval worker: data/hts_table.py, tracked data/raw/hts/manifest.json, tests/data/, eval/, tests/eval/.
- Engine worker: engine/, tests/engine/, tests/integration/test_workflow.py (only to update/add strict-extraction cases, not API approval payloads).
- API/UI worker: api/, tests/api/, web/, new tests/integration/test_review_api.py. Parent integration test_workflow approval payload changes reserved to parent.
- Parent: contracts if required, shared status/docs, final verification. No worker Git staging/commits/branch switches or shared status edits.

## Locked cross-worker seams

1. `load_table(chapters=...)` keeps its signature. Edition must be immutable under file timestamp/clone changes and independent of the chapter subset requested. Use verified tracked release metadata plus a content hash of the full supported chapter set. Do not relabel an unverified historical export as the current release merely because notes share a release number.
2. `engine.extractor.ExtractionUnavailable` is a safe RuntimeError subclass. `engine.pipeline.classify_text(text, *, case_id, strict_extraction=False)` keeps ordinary API behavior, but in strict mode raises ExtractionUnavailable for provider/schema/internal-document failure instead of caching it as an abstention. Existing classify_documents and classify_facts signatures unchanged. Eval runner calls classify_text with strict_extraction=True, passes load_table().edition to report, and includes stable edition + engine/pack/prompt fingerprint in cache provenance. Failed extraction is never cached.
3. Approval request must include `expected_result_created_at` (ISO timestamp of the visible ClassificationResult); API rejects missing/stale identity with422/409, respectively. UI always sends it; mock enforces the same rule. Case-bound SKU must match; for an unbound case, initial approval binds it, and subsequent approvals cannot redirect it to a different SKU. Preserve existing response models and paths.
4. FactSpec name/type validation happens at the correction boundary, units come from spec.unit, null removes the override fact rather than inserting invalid data. Parent already made this narrow fix in api/main.py; preserve it and cover regressions. Supplier emails must never ask for internal `__...` extraction markers.
5. Parent changed Anthropic API-key header to x-api-key; preserve and assert request headers without exposing secrets.

## Verification and limits

- No live providers, paid calls, held-out reads/tuning, deployment, public posting or submission.
- All fixes need meaningful regressions reproducing Claude's cases, no blanket relaxation or facts inferred from silence.
- Realistic supported quotes may be interpreted semantically; unresolved/inadequate evidence must still hold. Missing lists contain actual branch-required facts, not optional facts merely touched by earlier nodes. Gate routing must use typed state, not human message wording.
- Real UI/API browser test must use actual API, extractor and packs with a clearly fake LLM transport; no runtime production mock switch. Verify correction, denial, approval identity and audit behavior.
- A second independent Claude review of the resulting checkpoint follows closure of the must-fix set.
