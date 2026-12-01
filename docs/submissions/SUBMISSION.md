# Tariff Trail — submission draft

Event: "Agents that act. Systems that answer." Submit through
https://www.studentchakra.com/hackathons/2 (rules: https://accountable-agents.devpost.com/rules).
**Deadline: Tue 1 Dec 2026, 03:30 Eastern (Toronto).**

Fields marked **[USER]** need the team's own answer. Nothing here invents team, eligibility or
results. Every number below points to a file in `evidence/` or `eval/`.

---

## Name

Tariff Trail

## Judge access

Interactive workflow demo: https://tariff-trail-demo.vercel.app

Five-minute guide and captioned workflow video: https://tariff-trail-demo.vercel.app/judge-guide.html

No login, installation or API key required. This hosted version uses simulated extraction
and browser-memory fixtures to demonstrate decision inspection, permission refusals,
approval, correction, revert and audit verification. It does not run the Python tariff engine
or live AI extraction; use its four supplied scenarios. Reload to reset. Real backend setup
and evidence are available at https://github.com/dsnothing/tariff-trail.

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

1. An analyst gives it a source it has never seen: pasted text, a text file, a PDF with a text
   layer, a product photo, or a public product URL. Scanned pages are an **experimental,
   optional** path (local Windows OCR); if it fails or reads poorly, the analyst pastes the
   text instead, and OCR-read facts always need a person's review.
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

## A scripted incorrect decision and how it was handled

Video: `evidence/submission/video/tariff-trail-workflow.webm` (2:13, 1280x800; index in
`evidence/submission/video/README.md`). **This is a simulation run:** every step is done in the real web UI against the real
API; only the LLM reading step is a recorded response, and a SIMULATED EXTRACTION caption says
so on every frame.

- 00:06 In this scripted run, the recorded reading response deliberately takes an outdated care-tag line ("previously listed 100% polyester")
  as the fibre, and the rules correctly turn that wrong fact into a wrong code, 6109.90.1007
  (32% duty). The system is wrong here because its input fact is wrong.
- 00:14-00:33 The analyst opens the decision chain, sees fibre decided the code, clicks the
  fibre fact, and the highlighted source shows the quote was a superseded draft.
- 00:33-00:52 The analyst corrects fibre to 100% cotton with a note. The old result is
  withdrawn and approval is blocked until the analyst clicks "Classify again", which gives
  6109.10.0012 (16.5%). The analyst's attempt to approve is refused (HTTP 403).
- 00:59-01:39 A broker approves version 1. Later a broker wrongly marks the shirt as thermal,
  reclassifies and approves a wrong version 2 (6109.10.0011). The mistake is found, and the
  broker reverts to version 1 with a required reason; the register keeps all three versions.
- 01:46-01:53 A supplier spec with a hidden instruction to assign a duty-free code is flagged,
  the instruction is ignored, and the case goes to broker review.
- 02:01-02:13 The audit log shows every step, including the denied attempt, and the hash chain
  verifies.

## Built with

Python 3.14, FastAPI, Pydantic v2, SQLite, pytest; React 19, TypeScript, Vite, Playwright;
LLM adapter for Google Gemini, OpenAI or Anthropic chosen by environment variable (live-tested
with Google Gemini only); pypdf for PDF text layers, pypdfium2 to render scanned pages, Windows.Media.Ocr for the
experimental local OCR path (optional; provider OCR or manual paste otherwise), Pillow for images;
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
- **Scanned-document OCR is experimental and we make no OCR accuracy claim.** We set a 95%
  target, benchmarked local OCR on two frozen sets (the second was later also used to choose
  between OCR variants, so it is no longer a clean held-out set), did not reach it, and stopped
  measuring. The benchmark records and failures are kept unedited in `eval/ocr_bench/`,
  `eval/ocr_bench_v2/` and `handoffs/LEAD-OCR-10-FINAL.md`. OCR is optional: text layers,
  pasted text and URLs do not depend on it, and OCR-read facts are capped at confidence 0.75
  so a person must review them.
- Automated tests: **529 passed** on 30 Nov (`handoffs/LEAD-OCR-10-FINAL.md`), including the
  OCR reliability fixes (bounded cancellation, deadlines, a 90 s PDF budget, and keeping local
  photo text separate from provider text). On 1 Dec, **10 scoped live-runner and adapter tests passed** (`evidence/submission/live-final/tests.log`).
- Final live run (1 Dec): five bounded Google calls used a fresh AS Colour excerpt.
  One extraction completed on `gemini-3.5-flash` with low thinking, accepting one fact
  and rejecting five assertions. The real pipeline returned `needs_broker_review` with
  no HTS code. The other four calls ended in two HTTP 503 responses, one timeout, and
  one `MAX_TOKENS` result. This demonstrates live execution and a broker hold.
  Classification accuracy remains unverified. See `evidence/submission/live-final/RESULT.md`
  and `docs/submissions/TEST-CASES.md`.

## Source code and access

Public repository: https://github.com/dsnothing/tariff-trail (verified accessible signed out).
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
written handoff, and major waves were reviewed by a different agent (for example an independent security
review of URL and file ingestion found one blocker and six should-fix items, all fixed and
rechecked before acceptance; brief `briefs/sonnet-08-review.md`, outcome in `HANDOFF.md`).
Contracts were locked before parallel work started; the human team set scope, supplied the API
key, and makes every submission and attestation decision.

## What we would do next

Finish the woven pack, add footwear with real rulings, collect more post-2025 rulings for a real
held-out evaluation, and replace the demo role header with real sign-in.
