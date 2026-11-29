What this change does: The woven pack walks official tariff rows and holds unresolved branches. Its README correctly calls the implementation partial; green unit tests do not establish real-ruling coverage.
Role: independent L6 review. Skills: ponytail-review and karpathy-guidelines (full instructions read); canonical workflow, board, preferences, context policy and workforce catalog read.
Scope/gaps: local source review and deterministic probes only; engine/ is absent. No implementation, test-suite run, heldout reads, live calls, git mutations or shared-status edits.

Must fix:
1. [P1] Explicit height can contradict the babies' decision (packs/apparel_woven_62/__init__.py:138; packs/_textile_common/rules.py:154; data/raw/notes/ch62.txt:31).
   A cotton dress with intended_wearer=infant and body_height_cm=90 produces babies, 6209 and 6209.20. Note 5 limits babies to 86 cm; the shared helper lets the infant label override the measured height. Final code still holds on an unrelated unsupported branch, so this is a wrong intermediate decision, not an observed wrong final code.
   Minimal fix: reject the contradictory infant/height evidence before calling the shared helper; request a lead-owned shared-rule correction. Keep a regression for explicit height above 86 cm.

Should fix:
2. [P2] Scope requires negative coating evidence before establishing whether that fact affects classification (packs/apparel_woven_62/__init__.py:124-128; data/raw/notes/ch62.txt:33).
   All 13 woven DEV annotations stop here; even an explicitly sized 80-cm baby dress cannot reach 6209 without coated_or_laminated=False. The cited Note 1 does not impose that condition, and Note 6 expressly excludes 6209 from 6210 precedence.
   Minimal fix: resolve the relevant heading/exception before applying coating-dependent holds, and cite the applicable provision. Preserve review for genuine coating ambiguity; never populate absent booleans with False merely to improve matches.
3. [P2] An already excluded shirt asks for irrelevant facts (packs/apparel_woven_62/__init__.py:155-159; data/raw/notes/ch62.txt:28).
   With pockets_below_waist=True, bottom_tightening=False and sleeveless missing, a men's shirt returns NEEDS_INFO instead of reaching 6211. Note 4 already excludes 6205 regardless of sleeve status. Missing bottom_tightening similarly blocks an already excluded item.
   Minimal fix: stop checking further disqualifiers once one is proven true; preserve conflicts for facts actually needed by the resulting branch.
4. [P2] Citations are present but incomplete for several claimed rules (packs/apparel_woven_62/__init__.py:73-91,124-125,153,193; data/raw/notes/section_xi.txt:32-38,146).
   Scope's 6210 review and suit review receive only Chapter Note 1, not Notes 6 and 3. Fibre cites Subheading Note 2(A), which refers onward to Note 2, but omits the predominance, tie-break and aggregation text actually used. Wearer, shirt exclusions, scarf boundaries and selected tariff-line descriptions do have relevant local excerpts.
   Minimal fix: attach the exact applicable notes and the referenced fibre provisions; assert citation content for these branches, not just nonempty refs/no TODO (tests/packs/test_apparel_woven_62.py:157-165).
5. [P2] DEV verification does not exercise the claimed priority coverage (tests/packs/cases_62.jsonl:1-20; tests/packs/test_apparel_woven_62.py:18-25,198-206; packs/apparel_woven_62/README.md:8-13).
   Expected headings: six 6216, four 6217, four 6207, two 6208, two 6205, one 6206, one 6204, zero 6203. Unit fixtures prefill every extra boolean False; the DEV test checks annotation structure without replaying decisions. These are not all outside Chapter 62; many are outside implemented paths, and this sample cannot validate trouser coverage.
   Minimal fix: retain these hard cases and add a declared, description-based DEV sample spanning priority branches, annotate only supported facts, and record per-node holds. Do not select against heldout answers or fill unknown facts from labels.

Verified distinction: local replay returned no code in 20/20 cases: 13 missing coating, four mixed construction, three low-confidence special fabric. Mixed/special-fabric holds follow the brief; missing branch facts such as composition, certification or compact yarns remain valid holds where applicable. Every recorded span matched its DEV input; all 20 expected codes exist in the current table, so obsolete-code absence does not explain this replay. The reported 78 test passes were not independently rerun.
Verdict: fix 1 before relying on the decision trail; resolve 2-5 before claiming representative real-ruling coverage. Keep status partial.
