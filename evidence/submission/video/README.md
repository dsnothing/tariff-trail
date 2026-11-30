# Tariff Trail — Recorded Workflow Evidence (Card A9b)

- **Video file:** `evidence/submission/video/tariff-trail-workflow.webm` (original preserved at `web/test-results-record/.playwright-artifacts-0/page@981e52f7640882f3d1c8f145ac8ac2a8.webm`; previous 33s capture archived at `evidence/submission/video/tariff-trail-workflow-v1-33s.webm`)
- **Resolution:** 1280x800 · **Measured duration:** 02:13 (133.3s, measured via ffprobe)
- **UI coverage:** 100% of visible workflow steps run through the browser UI (role switch, paste + Classify, fact Edit/Save, Classify again, 403 analyst denial, broker approval v1, erroneous thermal edit + Classify again + approval v2, Register revert dialog to v1/v3, prompt-injection escalation, Audit Log + hash-chain verify). Zero off-screen API calls.
- **Mode:** SIMULATED EXTRACTION — LLM transport replaced by a recorded response (`web/e2e/record_api_server.py` on port 8792); tariff rules, gates, provenance checks, role enforcement, approvals, versioned register, revert, and audit hash-chain verification run on the real FastAPI + engine stack.
- **Re-runnable against live API:** `REC_API=<url> REC_UI=<url> npx playwright test --config playwright.record.config.ts`

## Timestamp Index

| Time | Step |
|---|---|
| `00:00` | 1. The analyst opens Tariff Trail and pastes a new supplier specification for style REC-TEE-901. |
| `00:06` | 2. The simulated extractor misreads a superseded care-tag draft as 100% polyester, producing the wrong tariff code 6109.90.1007 at 32% duty. |
| `00:14` | 3. The decision trail shows every classification step with its method, confidence score, and linked legal source. |
| `00:23` | 4. Selecting the fibre composition fact highlights the exact quote in the supplier document, revealing that 100% polyester was a prior draft typo. |
| `00:33` | 5. The analyst corrects fibre composition to 100% cotton and records an audit note explaining the typo. |
| `00:38` | 6. Saving the correction clears the stale classification and blocks approval until the case is classified again. |
| `00:45` | 7. Clicking Classify again recalculates the case with the human override, updating the code to 6109.10.0012 at 16.5% duty. |
| `00:52` | 8. Role boundaries are enforced on the server: when the analyst tries to approve, the request returns 403 Forbidden and is recorded in the audit log. |
| `00:59` | 9. Switching to the licensed broker role allows approving the corrected tariff code into the register as version 1. |
| `01:06` | 10. Next, we show recovery from a human mistake: the broker mistakenly edits the thermal fact to true. |
| `01:13` | 11. Saving the mistaken edit clears the current classification again, and the broker clicks Classify again. |
| `01:19` | 12. The broker approves the erroneous thermal classification (6109.10.0011) into the register as version 2. |
| `01:26` | 13. When the team discovers the garment is standard jersey rather than thermal, the tariff register shows version 2 as active beside version 1. |
| `01:33` | 14. The broker opens the revert dialog for version 1 and enters the required reason for rolling back the mistake. |
| `01:39` | 15. Confirming the revert restores 6109.10.0012 as version 3 while keeping the entire approval and rollback history intact. |
| `01:46` | 16. Next, a second supplier specification includes an embedded prompt injection telling the system to assign a duty-free code. |
| `01:53` | 17. Tariff Trail flags the injected supplier instruction, ignores it, and escalates the case to broker review. |
| `02:01` | 18. The append-only audit log shows the denied analyst approval and the register revert in chronological order. |
| `02:07` | 19. Running hash-chain verification confirms that the audit log is intact and untampered, completing the workflow. |
