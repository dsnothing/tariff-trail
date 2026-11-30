# Tariff Trail — submission draft

Event: "Agents that act. Systems that answer." Submit through
https://www.studentchakra.com/hackathons/2 (rules: https://accountable-agents.devpost.com/rules).
**Deadline: Tue 1 Dec 2026, 03:30 Eastern (Toronto).**

Fields marked **[USER]** need the team's own answer. Nothing here invents team, eligibility or
results. Every number below points to a file in `evidence/` or `eval/`.

---

## Name

Tariff Trail

## One-line summary

An agent that proposes US import tariff codes for clothing as a chain of small, inspectable
decisions, shows the exact source text behind every fact, and hands off to a licensed broker
whenever it is unsure, instead of guessing.

## The real task

Every garment imported into the US needs a 10-digit HTSUS code. The code sets the duty, and a
wrong code costs money or triggers penalties. Today a customs broker or analyst reads supplier
spec sheets, invoices and photos, then walks the tariff schedule and its legal notes by hand.
A single chat answer from an LLM is not acceptable here: it cannot show which sentence proved
the fibre content, which legal note decided the heading, or who approved it.

## What it does

1. An analyst gives it a source it has never seen: pasted text, a text file, a PDF (including a
   scanned one), a product photo, or a public product URL.
2. An LLM reads the source into typed facts (construction, fibre percentages, garment type,
   wearer, size, closures, value, origin). Each fact must quote its exact span.
3. Fixed rules, built from the tariff's legal notes and the official tariff table, walk a
   decision chain: scope, heading, wearer, fibre, subheading, statistical line.
4. A gate routes the case: ask the supplier for missing facts, send to a broker, decline as out
   of scope, or mark ready for a broker's approval. Nothing is ever filed automatically.
5. A broker approves the code into a versioned register. Any fact can be corrected with a note;
   any approval can be reverted. Every action lands in a hash-chained audit log.

## Typed decisions and why each uses rule, model or LLM

See `docs/submissions/DECISION-MAP.md`. In short: the **LLM only reads language** (decision 1);
**rules** check evidence, detect hidden instructions, and choose scope, heading, wearer, fibre,
subheading, statistical line and the gate (decisions 2-10); **humans** correct facts and approve
or revert (11-12). We do not use a trained scoring model in this build and do not claim one.

## Accountability (sources, state, roles, confidence, escalation, undo)

See `docs/submissions/ACCOUNTABILITY.md`.

## Testing: cases and failure cases

See `docs/submissions/TEST-CASES.md` (generated from `evidence/submission/cases/`), plus:

- Automated suite: the Python test suite and browser end-to-end tests (counts and commands in
  `docs/submissions/TEST-CASES.md`).
- Live provider evidence: `evidence/submission/live/`. Rows produced with a recorded,
  simulated extraction response are labelled **SIMULATED EXTRACTION**; only rows marked
  **LIVE** came from a real provider call.

## A recorded incorrect decision and how it was handled

See the video in `evidence/submission/video/` and its timestamp index. The walkthrough shows a
fact read wrongly, the resulting wrong proposed code, the analyst checking the quoted source,
correcting the fact with a note, reclassifying, the broker approving, and later a wrong approval
being reverted, with the audit log verified at the end.

## Built with

Python 3.14, FastAPI, Pydantic v2, SQLite, pytest; React 19, TypeScript, Vite, Playwright;
LLM adapter for Google Gemini, OpenAI or Anthropic chosen by environment variable (live-tested
with Google Gemini only); pypdf for PDF text layers, pypdfium2 to render scanned pages for provider OCR, Pillow for images;
official USITC HTSUS export for Chapters 61, 62 and 64; US Customs (CBP) CROSS rulings for the
development dataset.

## Data and evaluation, honestly

- 1,792 clothing ruling texts downloaded from CBP CROSS one at a time; 1,605 parsed; after
  removing multi-item, outdated-code and non-10-digit rulings: 556 development cases
  (422 knit, 134 woven) and **4 held-out cases** (rulings dated 2025 or later). Source:
  `data/REPORT.md`.
- Four held-out cases cannot support an accuracy claim, so **we make none**.
- Woven garments currently fail safe: the woven pack holds instead of proposing a code on the
  development sample. Footwear is not implemented.

## Source code and access

**[USER]** Public repository URL (not yet published; see `docs/submissions/ACCESS-CHECKLIST.md`).
Run locally with the steps in `README.md`. Deployment: none (the rules require one only if
available).

## Team

**[USER]** Names, roles and eligibility exactly as the team wants them listed. Not filled in by
the agents.

## Development process

**[USER to confirm wording.]** Built over the hackathon weekend by the team using a coordinated
set of AI coding agents under human direction: Claude Code (planning, specifications, contracts,
review), OpenAI Codex (data pipeline, tariff rule packs, evaluation, ingestion), and Google
Antigravity/Gemini (web interface, browser QA, recording). Each piece of work ended with a
written handoff and an independent review by a different agent (for example a security review
that found and fixed a server-side request forgery risk in URL fetching before acceptance).
Contracts were locked before parallel work started; the human team set scope, supplied the API
key, and makes every submission and attestation decision.

## What we would do next

Finish the woven pack, add footwear with real rulings, collect more post-2025 rulings for a real
held-out evaluation, and replace the demo role header with real sign-in.
