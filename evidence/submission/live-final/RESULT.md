# Live fresh-input result ? 2026-12-01 UTC

**A real provider extraction completed, and the real pipeline held the case for broker review. No tariff code was produced.**

Five bounded inference calls used the fresh private Gemini key. The missing original credential and excluded unrelated secret were never used. No automatic retries, fallback provider, OCR, held-out data, fabricated facts, or product changes.

| Call | Request | Requested model / thinking | Actual outcome | Seconds |
|---|---|---|---|---|
| 1 | plain | gemini-3.8-flash / default | http / 503 | 8.319 |
| 2 | tiny | gemini-3.8-flash / default | timeout / no HTTP response | 45.121 |
| 3 | extract | gemini-3.8-flash / default | http / 503 | 2.027 |
| 4 | extract | gemini-3.5-flash / default | incomplete / MAX_TOKENS | 21.937 |
| 5 | extract | gemini-3.5-flash / low | completed | 6.304 |

Call 5 completed with real JSON: one accepted fact, `garment_category = Staple Tee`, quote `Staple Tee`, Python character offsets [0,10). Five proposed assertions were rejected and preserved (offset, grounding and composition constraints); no rejected assertion was promoted to fact. See full raw model JSON, accepted facts, rejected facts, source document, and all pipeline decisions in report.json.

Final gate: `needs_broker_review`; code: null; missing required facts: `fabric_construction`, `fibre_composition`. Accepted fact quote matches the saved original input exactly. This is a successful live extraction-and-hold demonstration, not proof of correct ten-digit classification or measured model accuracy. Supplier input is a selected public manufacturer excerpt, not an actual customer upload or lot-specific specification.

Diagnostic conclusion: plain text with no extraction schema also returned HTTP 503 UNAVAILABLE with Google's explicit high-demand message, so at least that failure was independent of extraction schema. The tiny schema probe timed out; it did not return a schema validation error. Full extraction on the 3.5 alias first exhausted output tokens, then completed with low thinking; this single comparison does not prove a causal cure. Official docs say the 3.5 alias automatically routes to 3.6; the existing JSON adapter does not retain the actual served model version. No inference that all prior errors were caused by capacity is warranted.

Verification: 10 scoped offline tests passed in 0.88s (tests.log). Offline test responses were written only under removed pytest temporary directories and never counted as live calls. Production engine/extractor and broker/provenance gates are unchanged.
