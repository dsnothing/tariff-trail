# Tariff Trail — Visual & Keyboard QA Report (Card A9)

- **Viewports inspected:** 1280x800 and 375x812 across all 6 workflow screens + `break-ui` worst-case fixture (`?data=worst` at 375px).
- **Automated assertions:** `web/e2e/qa-keyboard.spec.ts` (Tab order, visible `:focus-visible` rings, Enter/Space activation, ArrowLeft/ArrowRight roving tabindex, Register revert modal focus + `Escape`, 0px horizontal overflow, 0 uncaught page errors).

## Findings by Severity

| # | Severity | Screen / File | Finding | Status |
|---|---|---|---|---|
| 1 | Medium | `EvaluationScreen` / `web/src/styles/app.css` | Long button label (`Preview chart layout with placeholder data (not real results)`) overflowed horizontally at 375px (`426px > 375px`) due to global `.btn { white-space: nowrap }`. | **Fixed** (added `.btn { white-space: normal; max-width: 100%; text-align: center; }` in `@media (max-width: 520px)`). |
| 2 | Medium | `RegisterScreen` / `web/src/components/RegisterScreen.tsx` | Revert confirmation modal (`role="dialog" aria-modal="true"`) did not move focus into the dialog on open or close on `Escape`. | **Fixed** (focuses `#revert-note-input` on open; `Escape` closes when not busy; asserted in `qa-keyboard.spec.ts`). |
| 3 | Low | `CaseViewScreen` | After saving a fact override, `result` is invalidated and no in-UI "Reclassify" button is shown; user must trigger `POST /cases/{id}/classify` via API or reload. | **Fixed by Overseer** (Classify again button, `data-testid="reclassify-button"`; driven in `web/e2e/real-api.spec.ts` and the recording). |

## Screenshot Index (`evidence/submission/qa/`)

- `01-new-case-1280.png`, `01-new-case-375.png`
- `02-case-view-1280.png`, `02-case-view-375.png`
- `03-drafts-1280.png`, `03-drafts-375.png`
- `04-register-1280.png`, `04-register-375.png`
- `05-audit-log-1280.png`, `05-audit-log-375.png`
- `06-evaluation-1280.png`, `06-evaluation-375.png`
- `07-case-view-worst-375.png` (`break-ui` worst-case data check at 375px)
