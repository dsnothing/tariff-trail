# Ingestion and live provider plan (wave 08) — locked 2026-11-29

Overseer: Claude Opus 5.5 (medium). Scope: URL fetching, product-photo reading, real PDF and scanned-PDF extraction, a real model provider, and a small live smoke test.
Not in scope: new tariff categories, changes to packs, decision logic, gates, approvals, corrections, audit/revert, result identity. No held-out reads or tuning.

## Team and skills

| Agent/model | Role | Card | Skills | Known gaps |
|---|---|---|---|---|
| Claude Opus 5.5 medium | Overseer, contracts, integration, live smoke, browser spot check | this file | delegate, karpathy-guidelines | No provider key in env; needs user secret |
| Codex gpt-6.1-sol medium | Backend ingestion, provider adapter, tests | `briefs/codex-08-ingestion.md` | karpathy-guidelines, pdf | No live key; build against fakes |
| Gemini 4 Neon medium | Frontend modes, original viewer, mocks, E2E, screenshots | `briefs/antigravity-08-ingestion-ui.md` | UI-ENTRY workflow (frontend-design, ui-ux-pro-max as UI-ENTRY selects) | Backend lands in parallel |
| Claude Sonnet 5.5 medium | Independent security, test and contract review (read-only) | `briefs/sonnet-08-review.md` | ponytail-review | — |

## Ownership (shared checkout, strictly disjoint; workers never stage, commit or switch branches)

- Overseer only: `contracts/**`, `web/src/types/generated/**`, `briefs/**`, `HANDOFF.md`, `PLAN.md`, git commits.
- Codex: `api/**`, `engine/**`, `tests/**`, `scripts/**` (new), `requirements.txt`, `pyproject.toml`, `README.md`, `handoffs/CODEX-08.md`, `eval/live/**` (new). Test fixtures go under `tests/fixtures/ingestion/`.
- Gemini: `web/src/components/**`, `web/src/api/client.ts`, `web/src/mocks/**` (not `mocks/fixtures/*` generated copies), `web/src/types/api.ts`, `web/src/*.css`, `web/e2e/**`, `web/playwright*.ts`, `handoffs/ANTIGRAVITY-08.md`, `handoffs/screens-08/**`.
- Nobody edits packs, `engine/pipeline.py` decision logic beyond the provenance hook below, or held-out eval data.

## Locked contract 1: SourceDocument (already in `contracts/models.py`, types regenerated)

New optional fields: `origin` (pasted_text | uploaded_text | url_page | pdf | image_observation; default pasted_text), `media_type`, `byte_size`, `requested_url`, `source_url`, `page_count`, `segments: TextSegment[]` ({start, end, kind, page?}), `derivation` ({method, provider, model, at}), `limitations: string[]`, `has_original: bool`.
Segment kinds: `text`, `ocr`, `visible_text`, `observation`, `limitation`. Empty `segments` means the whole text is `text`. When segments exist they cover the text in order without overlap.
`kind` (DocKind): pasted/uploaded/url/pdf use `supplier_spec`; photos use `photo`. `trusted` is always false.

## Locked contract 2: HTTP API (additive; `POST /cases` stays byte-compatible)

| Endpoint | Role | Body | Success | Errors |
|---|---|---|---|---|
| `POST /cases` | Write | `{text, filename?, sku?}` (unchanged; origin = uploaded_text if filename else pasted_text) | `{case_id}` | as today |
| `POST /cases/url` | Write | `{url, sku?}` | `{case_id, origin, limitations}` | 422 not allowed (scheme, port, credentials, private or reserved address, too many redirects); 413 too large; 415 unsupported content type; 502 fetch failed or timed out; 503 page needs a vision provider that is not configured |
| `POST /cases/file` | Write | `{filename, content_base64, sku?}` (client media type ignored; server sniffs bytes) | `{case_id, origin, limitations}` | 400 bad base64 or empty; 413 over limit; 415 unsupported type (only UTF-8 text, PDF, PNG, JPEG, WEBP); 422 encrypted or unreadable PDF, or no readable text; 503 vision/OCR needed but provider not configured or failed (no case created) |
| `GET /cases/{id}/documents/{doc_id}/original` | Read | — | raw bytes with stored media type, `X-Content-Type-Options: nosniff`, `Content-Security-Policy: sandbox`, PDFs as attachment | 404 |

Error bodies are FastAPI `{detail: "<plain sentence>"}`; never include provider bodies, keys, internal IPs, or stack traces. Every create and every failure is audited (`case_created` with origin, raw sha256, source_url host; `ingestion_failed` with a category).

## Locked limits

File 8 MB decoded; request body 12 MB. PDF at most 30 pages; at most 5 pages sent to OCR per document (other scanned pages become limitations). A page whose text layer has fewer than 20 non-space characters counts as scanned. Extracted text at most 200,000 characters. URL: http/https only; ports 80 and 443 only; no user:password; at most 3 redirects, each re-validated; every resolved address must be globally routable (block loopback, private, link-local, CGNAT, multicast, reserved, unspecified, IPv4-mapped/6to4/NAT64 forms of these); connect to the validated IP (no second DNS lookup); 10 s total timeout; 2 MB response cap read in a streaming loop. Allowed fetched types: text/html, text/plain, application/pdf, image/png|jpeg|webp (routed to the same PDF/photo paths).

## Locked contract 3: provenance rules (`engine/provenance.py`, used by both extractor and pipeline revalidation of non-HUMAN facts)

1. A span must sit inside one segment. Spans that cross segments or touch a `limitation` segment are invalid evidence.
2. `observation` spans may only support visually observable facts: `garment_category, front_closure, features, sleeveless, pockets_below_waist, all_white, corduroy, blue_denim, bottom_tightening`. Boolean `false` from an observation is allowed only for `sleeveless` and `all_white`. Anything else that relies only on observation spans is dropped (abstain: the fact stays missing; not a conflict), so fibre composition, weight, value, origin, construction etc. are never inferred from a photo.
3. A fact with any `ocr`, `visible_text` or `observation` source gets confidence capped at 0.75 and the note "Machine-read from <scanned page N | product photo>; verify against the original." (0.75 is below every pack's 0.8 minimum, so broker review is required.)
4. All fetched, OCR and photo text goes through the existing suspicious-instruction detector and stays untrusted.
