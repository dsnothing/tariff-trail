# Description-selected DEV follow-up

Selection was fixed from DEV input descriptions and file order, without using expected codes or pack predictions. Only data/processed/eval_cases_dev.jsonl was read; no heldout dataset was read.

Among Chapter 62 records containing the word `woven`, take the first two descriptions containing pants/trousers/jeans; first one containing `dress made`; first two containing `woven shirt` or `is men\u2019s shirt`; and first one containing `woman\u2019s garment`. These literal description strata are executable in the provenance test. The women's garment is a candidate for review, not an assertion that the item is a blouse. There are no explicit `blouse` descriptions in this woven pool. The sample therefore cannot establish real DEV coverage of 6206. That remains a synthetic-fixture-only path.

Selected: cbp_963118, cbp_963906, cbp_N053403, cbp_H155526, cbp_N279035, cbp_N302843. Three overlap the original hard twenty. Report the samples separately: 20 original, 6 priority, 23 distinct records. Do not sum overlapping samples as independent cases.

Facts were hand annotated from exact source spans. Cotton flannel without percentages does not establish 100% cotton. A sleeve description proves sleeveless=False, but not absence of pockets, coating, or bottom tightening. Pockets are not assumed above the waist. Specialist fibres in N279035 were not mapped by guess. A shirt collar alone does not prove a blouse/shirt category for N302843. No coating, certification or compact-yarn negative facts were invented. Expected codes were copied only after selecting descriptions and do not supply annotation facts.

Replay: dev_replay.json records every node's actual answer, status, confidence and reasons, plus final code/reasons. Original hard sample: 0/20 exact, 20 abstentions. Priority supplement: 0/6 exact, 6 abstentions. Existing historical codes were neither replaced nor asserted to match the current edition. This is an evidence/missing-facts audit, not representative accuracy validation.

Priority holds: trousers/dress need coating evidence; one trouser also lacks percentages. Shirts need pocket-position evidence, and the protective shirt also lacks safely normalized composition. The women's garment lacks a sufficiently precise category. The original sample additionally has mixed/nonwoven construction, unsupported accessory/table branches and missing composition. Removing the blanket scope gate reveals these genuine later holds; it does not create verified final classifications.

Specialist limitations: 6210 fabric-heading determination and possible Chapter 39/40 exclusions need broker review; nonwoven remains a low-confidence scope hold. Measured woven babies at or below 86 cm bypass only the 6210 priority check under Notes 5/6, not a general determination of all possible section exclusions. Suits/ensembles remain low confidence, now citing full Note 3. Fibre citations cover the shared helper's predominance, tie and aggregation rationale; they do not validate unimplemented pile, embroidery or unusual-material treatment. Full specialist legal coverage remains unresolved.

Original-case provenance limitation: cbp_963771 and cbp_H036076 are absent from the current DEV file. Their frozen annotations are replayed unchanged, but their original source spans were not reverified against another split or a replacement source. Exact-span checks in the follow-up suite cover the new six annotations; the original twenty retain their existing structure checks.

Follow-up verification: `.venv/Scripts/python.exe -m pytest tests/test_contracts.py tests/packs/test_apparel_woven_62.py -q --basetemp eval/.pytest-woven-followup` passed: 95 tests, 41.53 seconds. Parent fixes 1/3 and their three regressions were preserved. No shared source edits, git mutations, live networking, LLM calls or heldout reads were performed. Role: rules engineer; skills: karpathy-guidelines and systematic-debugging. Source references: data/raw/notes/ch62.txt (Notes 3, 5, 6), data/raw/notes/section_xi.txt (Note 2 and Subheading Note 2), official local data/raw/hts/hts_ch62.json via data/hts_table.py. Remaining gaps are described above.

SHA-256 handoff fingerprints (relative to project root):
- `packs/apparel_woven_62/__init__.py`: `815fd6cfea01b593f842d2dfcd1e5bed2d67c86a2ec33fd7f98aad21603e1cae`
- `packs/apparel_woven_62/README.md`: `e10b6cf269ae37e6d8f1b7da905436fda7abc5a86e0dbabcc869c9a18c7e4532`
- `packs/apparel_woven_62/dev_replay.json`: `3a1333b3cbc59fb49a41edefb6c371aa34c3ac103c1cdc30c0bda8d32c221ad8`
- `tests/packs/test_apparel_woven_62.py`: `92942b95f9028dad19206ac3c71b263f04d4d98e6da07d2a343d6e320382090e`
- `tests/packs/cases_62_priority.jsonl`: `5b9ba97224b6e52c2e686ea6132d75101f425a9087d3321b774305957df6afd5`
- `tests/packs/cases_62.jsonl`: `0bafc0aea82437ff5e1f56d06d924929a1a1244931843f31b7772ffd34d86973`
