# Brief antigravity-01-web — the web interface

## Objective
Build the screens the judges will see in the demo. They must make every decision, its method,
its confidence and its legal source visible at a glance, and make the human-control features
(approval, refusal, undo, audit) obvious and easy to use.

## Ownership and isolation
- Edit ONLY: `web/`.
- Do NOT touch anything else. Read `contracts/` but never edit it.
- Isolation: own git worktree, branch `agent/antigravity-01-web`.

## Read first
- `PLAN.md` — especially the **HTTP API** table. Build against it exactly.
- `contracts/schemas/*.schema.json` — generate TypeScript types from these
  (e.g. `json-schema-to-typescript`) into `web/src/types/generated/`. Do not hand-write the types.
- `contracts/fixtures/example_*.json` — real example data (men's cotton T-shirt → `6109.10.0012`).

## Skills and rules
- Read `C:\Users\ds980_ugnlatu\OneDrive\Documents\ChatGPT\Skills & Efficiency\UI-ENTRY.md` first
  and follow its design workflow. Then the skills it points to, plus `frontend-design`,
  `emil-design-eng` and `break-ui` (paths: `C:\Users\ds980_ugnlatu\.agents\skills\<name>\SKILL.md`).
- All interface text in plain, simple, complete wording. No jargon without a short explanation
  (for example, "HTS code: the US import tariff code").
- The API may not exist yet. Build a mock API layer that serves the fixtures, switched by
  `VITE_API_BASE` (empty = mock mode). The mock must also simulate a 403 denial.

## Stack
Vite + React + TypeScript. Keep dependencies few. Playwright for end-to-end tests.

## Screens
1. **New case.** Paste or upload supplier text, optional SKU. Button: "Classify".
2. **Case view** (the main demo screen):
   - A banner with the outcome (`gate`) in plain words: "Ready for broker approval",
     "Needs broker review", "Waiting for supplier information", or "Outside what this system covers",
     plus the reasons.
   - The supplier document with highlighted text. Hovering or selecting a fact highlights the exact
     source text (`SourceSpan` start/end). Text flagged in `suspicious_instructions` is marked as
     "Ignored: looked like an instruction".
   - The decision map: one card per `DecisionResult`, in order, showing the question, the answer,
     a method badge (Rule / Model / AI reading / Person), a confidence bar, reasons, legal sources
     (expandable, with the excerpt) and similar rulings (links to rulings.cbp.gov).
   - Code and duty estimate, with a visible note that trade-agreement rates are never claimed automatically.
3. **Approval.** A role switcher for the demo (Analyst / Broker) that sets the `X-Role` header.
   The Approve button calls the API in both roles; when an analyst tries, show the server's 403
   message clearly ("Only a broker can approve. This attempt was recorded in the audit log.").
4. **Drafts.** Supplier-email and ruling-request drafts, with a "Copy" button and a clear
   "Not sent. A person must review and send this." label.
5. **Register.** SKUs with their active code; open a SKU to see every version; "Revert to this
   version" (broker only) with a confirmation step and a required note.
6. **Audit log.** A timeline of events for a case or for everything, and a "Check the log has not
   been altered" button that calls `GET /audit/verify`.
7. **Evaluation.** Our system vs the plain-LLM baseline: accuracy at 4/6/10 digits, how often each
   says "not sure", accuracy when ready, and a calibration chart (confidence vs actual accuracy).

## Acceptance and verification
- `npm run build` and `npm run test:e2e` pass in mock mode.
- E2E tests cover: classify → case view renders all decisions from the fixture; analyst approve → 403
  message shown; broker approve → register shows the entry; revert flow; audit verify.
- Works at 1280 px and 390 px wide, keyboard accessible, readable in light and dark mode.
- Run the `break-ui` skill's worst-case data check on the case view and fix what breaks.

## Later (not now)
Help record the demo video once the real API is connected (the lead will say when).

## Return format (keep it short)
1. Status: done | partial | blocked
2. Files changed: main paths — one-line summary
3. Contract deltas or mismatches found between the API table and the schemas, or "none"
4. Verification: commands + pass/fail
5. Risks / blockers: one line or "none"

Update your row in `PLAN.md` → Status when you start and finish.
