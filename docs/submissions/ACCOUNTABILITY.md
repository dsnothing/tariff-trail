# Tariff Trail — accountability

This page answers, for a judge, six questions: where did each fact come from, what state is the
case in, who may do what, how sure is the system, when does it hand off to a person, and how is
a mistake undone. Every answer points to code or evidence you can open.

## 1. Sources (provenance)

- Every fact the system uses carries `sources`: the document id and the exact character span it
  came from. A fact whose span does not exist in the document, or does not support the value,
  is dropped (`engine/pipeline.py:56-73`).
- Supported inputs: pasted text, uploaded UTF-8 text, PDF (text layer per page), scanned PDF
  pages (experimental, optional OCR: local Windows OCR by default or the configured provider,
  up to five pages; no accuracy claim, manual paste is the fallback), product photos (provider
  vision),
  and public product URLs.
- Each part of a document is labelled by how it was obtained: `text`, `ocr`, `visible_text`,
  `observation` or `limitation`. Photo observations can support only visible facts such as
  sleeve length; they can never establish fibre, weight, value or origin.
- The original uploaded or fetched bytes are kept by hash and can be downloaded:
  `GET /cases/{case_id}/documents/{doc_id}/original`.
- URL fetching is restricted to public addresses (address pinned at connect time, every
  redirect re-checked, 10 second total limit, 2 MB cap), so a supplier link cannot make the
  server read internal machines.

## 2. State

- A case stores its documents, extracted facts, human overrides, the latest result and drafts
  in SQLite (`api/store.py`). Each save checks a revision number, so a stale browser tab cannot
  overwrite newer work (covered by `web/e2e/real-api.spec.ts`, "rejects stale review").
- The register (approved codes per SKU) is append-only and versioned:
  `GET /register/{sku}/history`.

## 3. Roles and permissions

| Role | May | May not |
|---|---|---|
| system (the software) | read documents, propose facts and a code, write drafts | approve, file, send, or change the register |
| analyst | create cases, upload, correct facts, classify, draft a supplier email | approve or revert the register, draft a ruling request |
| broker | everything an analyst may, plus approve, revert, draft a ruling request | — |
| admin | read-only access to cases, register and audit in the current build (reserved for managing users and tariff versions) | create cases, approve or revert |

The server enforces these roles on every request; denied actions return HTTP 403 and are written
to the audit log. **Limit:** identity is a demo header (`X-Actor`, `X-Role`), not real sign-in.

Nothing leaves the system. Emails and ruling requests are drafts only; there is no send or
filing integration.

## 4. Confidence

- Each fact and each decision has a confidence between 0 and 1.
- Rule nodes require 0.8. Facts read by OCR or from photos are capped at 0.75, so a person must
  confirm them before a code can be ready.
- The case's overall confidence is the lowest confidence among decided nodes, not an average,
  so one weak step cannot hide behind strong ones.

## 5. Escalation

The gate (decision 10 in `DECISION-MAP.md`) routes every case to one of four outcomes:

- `needs_supplier_info`: a required fact is missing. The system drafts a supplier email naming
  exactly which facts it needs.
- `needs_broker_review`: conflicting facts, low confidence, instructions hidden in supplier
  text, invalid evidence, an unverified legal basis, or an internal validation failure.
- `out_of_scope`: no pack covers the product.
- `ready_for_approval`: every node decided with enough confidence. Still not filed: a broker
  must approve.

If anything inside the pipeline fails, the result is broker review with no code, never a guess
(`engine/pipeline.py:165-169`).

## 6. Undo (reversibility)

- A wrong fact: an analyst or broker overrides it with a required note; the override is a
  separate human fact, the original extraction stays visible, and the case is reclassified.
- A wrong approval: a broker reverts the SKU to any earlier version with a note. Revert writes a
  new version; history is never rewritten.
- The audit log is hash-chained. `GET /audit/verify` reports `ok` or the first broken entry.

The recorded incorrect-decision walkthrough is in `evidence/submission/video/` and described in
`SUBMISSION.md`.
