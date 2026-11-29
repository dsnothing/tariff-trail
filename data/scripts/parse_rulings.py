"""Parse local CBP downloads; never use this module to engineer pack rules.

Run from repo root: python -m data.scripts.parse_rulings
"""
from pathlib import Path
from datetime import date
from collections import Counter
import hashlib
import json
import re
from contracts import normalize_hts

ROOT = Path(__file__).resolve().parents[1]
CODE = re.compile(r'\b\d{4}\.\d{2}(?:\.\d{2}\.\d{2}|\.\d{4}|\.\d{2})?\b')
LEAK = re.compile(r'\b(?:subheadings?|headings?|classified|HTSUS)\b|\b(?:5\d|6[0-5])\d{2}(?:\s*[.\-]\s*\d{2,4})*\b', re.I)
STOP = re.compile(r'applicable subheading|is classified|classification of the|\bHOLDING\b|LAW AND ANALYSIS|\bclassifi(?:able|ed|cation under)\b|\b(?:subheadings?|headings?|HTSUS)\b|Harmonized Tariff|\bduty rate\b|\brate of duty\b', re.I)

class Drop(ValueError): pass

def product_facts(text: str) -> str:
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    facts = re.search(r'\bFACTS\s*:|^\s*FACTS\s*$', text, re.M)
    if facts:
        body = text[facts.end():]
        body = re.split(r'\b(?:ISSUE|LAW AND ANALYSIS|HOLDING)\s*:|^\s*(?:ISSUE|LAW AND ANALYSIS|HOLDING)\s*$', body, flags=re.M)[0]
    else:
        dear = re.search(r'\bDear[^:;,\n]{1,100}[:;,]', text, re.I)
        if not dear:
            raise Drop('no_facts_boundary')
        body = text[dear.end():]
    # Cut at the start of the sentence containing the first legal/answer cue.
    cue = STOP.search(body)
    if cue:
        before = body[:cue.start()]
        boundaries = list(re.finditer(r'[.!?][\s]+|\n\s*\n', before))
        body = body[:boundaries[-1].end()] if boundaries else ''
    body = CODE.sub('', body)
    body = re.sub(r'\b\d+(?:\.\d+)?\s*(?:percent|%)\s*(?:ad valorem)', '', body, flags=re.I)
    body = re.sub(r'^.*\b(?:you requested|your request|classification ruling|samples? (?:will be|are being) returned)\b.*$', '', body, flags=re.M | re.I)
    body = re.sub(r'\s+', ' ', body).strip()
    if LEAK.search(body): raise Drop('residual_leakage')
    if len(body) < 100: raise Drop('insufficient_facts')
    return body

def parse_ruling(raw: dict) -> dict:
    text = raw.get('text') or ''
    if not text: raise Drop('missing_text')
    ruling_no = (raw.get('rulingNumber') or '').upper()
    if not re.fullmatch(r'[A-Z]?\d{4,7}', ruling_no): raise Drop('invalid_ruling_no')
    try:
        when = date.fromisoformat(raw['rulingDate'][:10]).isoformat()
    except (ValueError, KeyError, TypeError): raise Drop('invalid_date')
    category = re.search(r'CATEGORY:\s*(Classification)\b', text, re.I)
    category = category.group(1).strip() if category else ''
    if 'classification' not in category.lower(): raise Drop('not_classification')
    codes = sorted({normalize_hts(m.group()) for m in CODE.finditer(raw.get('tariffs') or '')})
    if not codes:
        codes = sorted({normalize_hts(m.group()) for m in CODE.finditer(text)})
    facts = product_facts(text)
    styles = set(re.findall(r'\bstyle\s*(?:number|no\.?|#)?\s*[\"\u201c\u201d\']?([A-Z0-9][A-Z0-9/-]*\d[A-Z0-9/-]*)', facts, re.I))
    multi = (len(codes) > 1 or len(styles) > 1 or
             len(re.findall(r'applicable subheading', text, re.I)) > 1 or
             bool(re.search(r'\bstyles\b|\b(?:two|three|four|five|six|several|multiple|\d+)\s+(?:garments|items|samples|products)\b', facts, re.I)))
    return dict(ruling_no=ruling_no, date=when, category=category, tariff_numbers=codes,
                subject=raw.get('subject') or '', facts_text=facts, multi_item=multi,
                sha256=hashlib.sha256(text.encode('utf-8')).hexdigest())

def main():
    output = ROOT / 'processed'; output.mkdir(exist_ok=True)
    counts = Counter(); records = []; seen = set()
    # Snapshot file names: a continuing download is included on the next run.
    files = sorted((ROOT / 'raw' / 'cross').glob('*.json'))
    for path in files:
        try:
            raw = json.loads(path.read_text(encoding='utf-8'))
        except (json.JSONDecodeError, UnicodeError):
            counts['invalid_raw_json'] += 1
            continue
        try:
            if any(raw.get(k) for k in ('revokedBy','modifiedBy','operationallyRevoked')):
                raise Drop('revoked_or_modified')
            record = parse_ruling(raw)
            if record['sha256'] in seen: raise Drop('duplicate_text')
            seen.add(record['sha256']); records.append(record)
        except Drop as e:
            counts[str(e)] += 1
    (output / 'rulings.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in records),encoding='utf-8')
    summary = dict(downloaded=len(files), parsed=len(records), dropped=dict(sorted(counts.items())),
                   multi_item=sum(r['multi_item'] for r in records))
    (output / 'parse_summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary))

if __name__ == '__main__': main()
