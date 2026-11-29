# Tariff Trail

An AI system that assigns US import tariff codes to clothing (and possibly footwear) as a chain
of small, typed decisions, with provenance, permissions, confidence gates, human escalation,
undo and evaluation against real US Customs rulings.

Start with `PLAN.md`. Agent task briefs are in `briefs/`.

## Setup (Windows, PowerShell)

    py -3.14 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe -m pytest -q
