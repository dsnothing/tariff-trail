# Browser test fixture

Run `npm run test:e2e` for the mock suite and `npm run test:e2e:real` for the real API suite, sequentially from `web/`.
Install the repository Python requirements in `.venv` and run `npm ci` plus `npx playwright install chromium` first.
Both suites require port 4173 to be free; the real suite also uses 8769. Existing servers are not reused.

The real suite builds Vite with `VITE_API_BASE=http://127.0.0.1:8769` before previewing that bundle.
It starts the actual FastAPI application with a temporary SQLite database, actual extractor and tariff packs.
Only the LLM HTTP transport is replaced in the test fixture process (`tests/integration/test_review_api.py`).
The fake Anthropic transport asserts request headers and returns deterministic, grounded source spans.
No production bypass, real credentials, provider traffic, held-out data, or deployment is involved.
This is functional wiring evidence; it does not establish visual approval or live-provider readiness.
