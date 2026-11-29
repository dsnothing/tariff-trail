# Tariff Trail

An AI system that assigns US import tariff codes to clothing (and possibly footwear) as a chain
of small, typed decisions, with provenance, permissions, confidence gates, human escalation,
undo and evaluation against real US Customs rulings.

Start with `PLAN.md`. Agent task briefs are in `briefs/`.

## Setup (Windows, PowerShell)

    py -3.14 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe -m pytest -q

If Windows denies access to pytest's shared temporary folder, use a fresh
project-local directory:

    .\.venv\Scripts\python.exe -m pytest -q --basetemp tests/.tmp-readme

## Local API and web UI

Start the API from the repository root:

    .\.venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000

The default SQLite database is `api/tariff_trail.sqlite3` (ignored by Git).
Set `TT_DB_PATH` to choose another database. Authentication is a demo role model:
requests require `X-Actor` and `X-Role` headers; it is not production identity.

In another PowerShell terminal:

    cd web
    npm.cmd ci
    $env:VITE_API_BASE = 'http://127.0.0.1:8000'
    npm.cmd run dev -- --host 127.0.0.1

Without `VITE_API_BASE`, the web interface uses explicitly labelled in-memory
fixtures. Those screens do not demonstrate live extraction or model accuracy.
The engine needs a configured LLM provider for extraction. Set `TT_LLM_PROVIDER`
to `google`, `openai`, or `anthropic`, and `TT_LLM_MODEL` to a model available to
your provider account. Set the matching `GEMINI_API_KEY`, `OPENAI_API_KEY`, or
`ANTHROPIC_API_KEY` in the API process environment. Never put keys in web/Vite
variables. Without configuration, classification returns a review-required
outcome rather than inventing facts. Provider transports have mocked tests;
live-provider compatibility is not yet verified.

The API allows the local Vite origins on port 5173. Use `TT_CORS_ORIGINS` for a
different comma-separated list of allowed origins. Actions only create drafts
and versioned local register entries; nothing is sent or filed externally.

## Current evidence limits

The tariff exports are identified by the tracked, content-addressed snapshot in
`data/raw/hts/manifest.json`, independent of file timestamps or chapter selection.
Their named USITC release is not verified. The separately downloaded legal notes
identify themselves as 2026 HTS Revision 23; that does not establish the release
of the tariff exports. Earlier dated export labels in historical evidence are
superseded by this snapshot identity.

See `data/REPORT.md` for the filtering counts. The finalized time split contains
556 development cases and only four held-out cases; it cannot support broad
accuracy claims. Woven development samples currently abstain on every case.
Footwear has no evaluation cases and remains outside the verified scope.
Raw CBP downloads are local-only because their metadata retains transient signed
document URLs; processed datasets omit those URLs.
Raw-file hashes in `data/task-handoff.json` describe the original local evidence
snapshot; validating that entire manifest requires the local-only raw downloads.


## Source ingestion

Pasted text keeps the existing `POST /cases` flow. `POST /cases/file` accepts
`{filename, content_base64, sku?}`; bytes determine the type, not the filename.
Supported files are strict UTF-8 text, PDF, PNG, JPEG and WEBP.
`POST /cases/url` accepts `{url, sku?}` and fetches public HTTP/HTTPS sources.
Original uploaded/fetched bytes are retained by hash and can be downloaded at
`GET /cases/{case_id}/documents/{doc_id}/original` with the existing demo headers.

Limits: 8 MB decoded files, 12 MB request bodies, 200,000 extracted characters,
30 PDF pages, and five OCR pages per PDF. URL fetching allows ports 80/443,
three redirects, a ten-second total deadline and 2 MB streamed responses.
Every DNS answer and redirect must resolve to public addresses; connections use
a validated IP and HTTPS verifies the original hostname. No remote scripts run.

PDF text layers retain page evidence. Pages with fewer than 20 non-space
characters require provider OCR. Without a provider, readable pages remain and
unread pages have explicit limitations; an entirely scanned PDF returns 503.
Photos yield visible observations and printed text, never inferred composition,
weight, value or origin. Machine-read evidence is capped at 0.75 confidence and
requires original-source verification. Supplier text, fetched pages and image
text remain untrusted, including any instructions printed in them.

Provider configuration uses `TT_LLM_PROVIDER`, `TT_LLM_MODEL`, the matching
`OPENAI_API_KEY`, `ANTHROPIC_API_KEY` or `GEMINI_API_KEY`, and optional
`TT_VISION_MODEL` for image/OCR calls. Model selection remains explicit configuration. `TT_LLM_TIMEOUT_S` sets the per-request timeout (default 30, bounded 5-180 seconds); vision calls can take over a minute when the provider is busy.
Suggested starting model IDs: OpenAI `gpt-6.1-sol`, Anthropic `claude-sonnet-5-5`,
Google `gemini-4-hydrogen`. Account access and model availability require live verification.
Wire references: [OpenAI images](https://developers.openai.com/api/docs/guides/images-vision),
[Anthropic messages](https://platform.claude.com/docs/en/api/messages),
[Gemini generateContent](https://aistudio.google.com/api-reference/generate-content).
The current Anthropic reference lists `anthropic-version: 2026-10-21`.

After configuring the environment, run `.venv/Scripts/python scripts/live_smoke.py`.
This opt-in command makes at most three requests: pasted-text extraction, a tiny
synthetic product photo, and one synthetic scanned PDF page. The image probes test
ingestion without another extraction request. It writes a sanitized dated JSON
report under `eval/live/`; it never prints credentials or provider error bodies.
OCR and vision can misread text; unread pages and non-visible details require supplier evidence.
