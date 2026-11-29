# Chapter 61 integration handoff
Status: partial; conservative classification implemented, remaining legal branches hold.
Role/skill: Codex rules engineer; karpathy-guidelines; no remaining runtime tool gap.
Entry point: packs.apparel_knit_61.PACK; locked contracts and shared rules unchanged.
Verification: .venv/Scripts/python.exe -m pytest tests/test_contracts.py tests/packs/test_apparel_knit_61.py -q ? 103 passed (95 pack, 8 contract).
Selected real DEV annotations: 13/20 exact ten-digit matches; seven NEEDS_INFO; held-out cases never opened.
Holds: N003181 unsupported lounge-top category; N015970/N043340 missing wearer; N014139/N020089/N075297/N108927 missing knit-to-shape evidence.
Ten-digit coverage: 6105/6106 cotton, man-made, wool and high-silk branches; 6109 cotton/man-made; 6110 cotton/man-made branches.
Six-digit coverage: selected paths in all 6101?6117; hosiery only socks/compression; sets, unsupported fibres and other statistical branches hold.
Citations: exact archived USITC Revision 23 note excerpts plus actual table paths; missing note files produce explicit TODO and confidence capped at 0.6.
Important extractor additions: bottom_tightening, shirt_exclusions_absent, stitches_per_2cm, sweater_statistical_definition, knit_to_shape, playsuit_part, leather_weight_pct; see fact_specs for complete definitions.
Dev annotation evidence is embedded as SourceSpan quotes; selected development examples are not unbiased accuracy evidence. Broker/legal review remains required.
No staging, commits, branch switches, PLAN/HANDOFF edits or shared-file changes; parent integrates. File SHA-256 values follow.
packs/apparel_knit_61/__init__.py: 4229c71ac976d7cabba94022ac9cd40a40e372dc0d122b2f675d4c2e46e57373; packs/apparel_knit_61/legal.py: 4fca15a3b30bd20296cf5de0d9b7fd00094f360d3dffdbc65b58315f63f34949; tests/packs/test_apparel_knit_61.py: e3035aa0024ef37c8ba3830276f23855c2d974343b9b3fc397588f2a6faae827; tests/packs/cases_61.jsonl: 79e61df7c676f52b5063c0f9e74138d2428a3987941da22dfe88538d9baa761b
