# Live provider smoke — 2026-11-29 (Overseer: Claude Opus 5.5)

Provider: Google Gemini API (`TT_LLM_PROVIDER=google`), key supplied by the user through a private T3 secret file; never printed, logged or committed. Report: `eval/live/smoke-2026-11-29.json` (synthetic fixtures only).

| Call | Model | Result |
|---|---|---|
| Model list (free) | — | Key valid; catalog listed |
| Text extraction | gemini-3.8-flash | Google 503 "high demand"; then our 30 s timeout |
| Text extraction | gemini-3.5-flash | One HTTP 400 INVALID_ARGUMENT (did not reproduce: schema alone, system alone and payload alone all accepted), then 503 "high demand" twice |
| Photo (vision) | gemini-3.5-flash | **OK**, 46-75 s. Observations: dark blue short-sleeved T-shirt, white label box. "100% cotton" placed under visible printed text, not observations. Gate `needs_supplier_info`; fibre/construction stayed missing (photo-only abstention held) |
| Scanned PDF OCR | gemini-3.5-flash | Failed after 136 s (provider busy; same period of 503s) |
| Old model | gemini-2.5-flash | 404, retired for new users |
| Photo (after review fixes, 19:1x UTC) | gemini-3.8-flash | **OK** via `ingest()`: observations (dark blue short-sleeved T-shirt graphic, white chest label area) and printed text kept separate |
| Full smoke rerun (19:10 and 19:17 UTC) | gemini-3.5-flash, gemini-3.8-flash | All failed: 503 "high demand" (photo, OCR) and a 170 s timeout (text). `eval/live/smoke-2026-11-29.json` holds this last failed run; `gemini-flash-latest` also timed out |

Fixes from this smoke: 30 s timeout was too short for vision; added `TT_LLM_TIMEOUT_S` (default 30, bounded 5-180). Smoke script now records error type and the derived transcript.
Proven live: request format for Google text+image, JSON-schema output, photo ingestion end to end. Not yet proven live: text extraction and OCR (provider capacity), OpenAI and Anthropic adapters (no keys). About 22 small calls total; stopped to keep spend minimal. Rerun later: `TT_LLM_PROVIDER=google TT_LLM_MODEL=gemini-3.8-flash TT_LLM_TIMEOUT_S=170 python scripts/live_smoke.py` with `GEMINI_API_KEY` set; no bulk evaluation.
