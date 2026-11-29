"""Build time-split, contract-validated evaluation cases from parsed rulings.

Run: python -m data.scripts.build_eval_cases
No pack rules are read or modified. Report examples are DEV ONLY.
"""
from pathlib import Path
from collections import Counter
from datetime import date
import json
import random
from contracts.models import EvalCase
from data.hts_table import load_table
from data.scripts.parse_rulings import LEAK

ROOT = Path(__file__).resolve().parents[1]
PACKS = {'61':'apparel_knit_61', '62':'apparel_woven_62', '64':'footwear_64'}

def make_case(record, table):
    if record['multi_item']: return None, 'multi_item'
    codes = record['tariff_numbers']
    if len(codes) != 1: return None, 'not_one_code'
    code = codes[0]
    if len(code.replace('.', '')) != 10: return None, 'not_ten_digits'
    if code[:2] not in PACKS: return None, 'outside_supported_chapters'
    if table.get(code) is None: return None, 'code_not_current'
    if LEAK.search(record['facts_text']): return None, 'residual_leakage'
    split = 'test' if date.fromisoformat(record['date']) >= date(2025,1,1) else 'dev'
    return EvalCase(case_id='cbp_'+record['ruling_no'], source='cbp_ruling', ruling_no=record['ruling_no'],
                    ruling_date=record['date'], split=split, pack_id=PACKS[code[:2]],
                    input_text=record['facts_text'], expected_hts=code), None

def main():
    out = ROOT / 'processed'
    table = load_table(); drops = Counter(); cases = []
    records = [json.loads(line) for line in (out / 'rulings.jsonl').read_text(encoding='utf-8').splitlines()]
    seen = set()
    for record in records:
        case, reason = make_case(record, table)
        if reason: drops[reason] += 1; continue
        if case.input_text.casefold() in seen: drops['duplicate_input'] += 1; continue
        seen.add(case.input_text.casefold()); cases.append(case)
    for split in ('dev','test'):
        (out / f'eval_cases_{split}.jsonl').write_text(''.join(c.model_dump_json()+'\n' for c in cases if c.split==split), encoding='utf-8')
    counts = {p: {s:sum(c.pack_id==p and c.split==s for c in cases) for s in ('dev','test')} for p in PACKS.values()}
    summary = dict(cases=len(cases), dropped=dict(sorted(drops.items())), counts=counts,
                   date_range=[min((c.ruling_date for c in cases),default=None),max((c.ruling_date for c in cases),default=None)])
    (out/'eval_summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    parsed = json.loads((out/'parse_summary.json').read_text(encoding='utf-8'))
    report = ['# Data quality report', '', 'Role: Codex data engineer. Skills: karpathy-guidelines, analyze-data-quality.',
              'Gap: CROSS search requires manual access; no search API was called. Shared data-skill references are absent.',
              '', '## Snapshot and filtering', '', f'Tariff edition: {table.edition}. Legal notes: 2026 HTS Revision 23.',
              f'Raw downloaded files in this snapshot: {parsed["downloaded"]}. Parsed: {parsed["parsed"]}.',
              f'Multi-item among parsed records: {parsed["multi_item"]}.',
              f'Parsed date range: {min((r["date"] for r in records),default=None)} through {max((r["date"] for r in records),default=None)}.', '', 'Parser drops (one first-failure reason per ruling):']
    report.extend(f'- {k}: {v}' for k,v in parsed['dropped'].items())
    report += ['', 'Evaluation drops (one first-failure reason per parsed ruling):']
    report.extend(f'- {k}: {v}' for k,v in sorted(drops.items()))
    report += ['', '## Accepted cases', '', '| Pack | Dev | Test |','|---|---:|---:|']
    report.extend(f'| {p} | {n["dev"]} | {n["test"]} |' for p,n in counts.items())
    report += ['', f'Accepted date range: {summary["date_range"][0]} through {summary["date_range"][1]}.',
               'Test means ruling date on or after 2025-01-01. No held-out examples or labels are shown here.',
               '', '## Five reproducible random development inputs', '']
    examples = random.Random(61).sample([c for c in cases if c.split=='dev'],min(5,sum(c.split=='dev' for c in cases)))
    for c in examples: report.extend([f'### {c.case_id}', '', c.input_text, ''])
    report += ['## Limitations', '',
               f'Held-out set size: {sum(c.split == "test" for c in cases)}. This small time-based sample cannot support strong accuracy or calibration claims.',
               'The supplied ruling IDs are an apparel search sample, not a representative sample of all imports. No footwear IDs were supplied.',
               'Single-item detection uses code count, style identifiers, plural styles, repeated answer clauses and explicit plural counts; this conservative heuristic can still miss an implicit multi-product description.',
               'Legal/answer cues truncate facts at the preceding sentence boundary. This may discard useful facts and does not prove semantic absence of every indirect hint.',
               'The automated full-set leakage check rejects tariff-shaped chapter 50-65 numbers and legal answer words. Numeric product identifiers that resemble headings are conservatively excluded.',
               'Revoked/modified rulings are excluded when the downloaded metadata flags them. Current-code existence does not establish that historical labels remain legally correct.',
               'The downloader resumes once with its original 1.5-second delay and five-error stop. Re-run parsing/build after it stops to refresh this snapshot.',
               '', '## Reproduce', '', '```', 'python -m data.scripts.parse_rulings', 'python -m data.scripts.build_eval_cases',
               'python -m pytest tests/test_contracts.py tests/data -q', '```', '']
    (ROOT/'REPORT.md').write_text('\n'.join(report),encoding='utf-8')
    print(json.dumps(summary))

if __name__=='__main__': main()
