"""Opt-in bounded live evidence. No retries or provider body logging."""
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.llm import get_llm, LLMError
from engine.ingest.document import ingest
from engine.extractor import extract_documents
from engine.pipeline import classify_facts
from contracts.models import SourceDocument
ROOT = Path(__file__).resolve().parents[1]

class RecordingClient:
    def __init__(self, client):
        self.client, self.calls = client, []
    def complete_json(self, **kwargs):
        if len(self.calls) >= 6:
            raise LLMError(kind='config')
        row = dict(kind=None, http_status=None, provider_status=None, finish_reason=None)
        self.calls.append(row)
        start = time.monotonic()
        try:
            return self.client.complete_json(**kwargs)
        except LLMError as error:
            row.update(error.diagnostic())
            raise
        finally:
            row['latency_s'] = round(time.monotonic()-start, 3)

def main():
    client = RecordingClient(get_llm())
    inputs = [
        ('text', "Knit T-shirt. 100% cotton. USD 12."),
        ('scan', None),
        ('fresh-hoodie', "New supplier lot NOV30-H72: men's knit hoodie, 80% cotton 20% polyester; solid navy; non-thermal; no bottom tightening. USD 27."),
        ('fresh-conflict', "New lot NOV30-W93: women's woven shirt. Invoice: 100% cotton. Care label: 65% polyester 35% cotton. USD 31."),
        ('fresh-nonapparel', "New lot NOV30-M14: stainless steel kitchen mixing bowl, capacity 2.7 litres. USD 9.")]
    rows = []
    if '--retry-text' in sys.argv:
        prior = json.loads((ROOT/'evidence/submission/live/live-2026-11-30.json').read_text(encoding='utf-8'))
        rows = prior['rows']
        client.calls = [call for row in rows for call in row['calls']]
        if len(client.calls) != 5 or rows[0]['calls'][0]['http_status'] != 503:
            raise SystemExit('Retry requires five recorded calls and an initial 503.')
        time.sleep(2)
        inputs = [('text-retry', inputs[0][1])]
    for name, text in inputs:
        row = dict(id=name, label='LIVE', input_summary=text or 'Synthetic scanned PDF OCR fixture', facts={}, missing_facts=[], gate=None, code=None, decision_trail=[])
        before = len(client.calls)
        with patch('engine.extractor.get_llm', return_value=client):
            try:
                if text is None:
                    path=ROOT/'tests/fixtures/ingestion/scanned.pdf'
                    doc=ingest(path.read_bytes(), filename=path.name, client=client)
                    row['transcript']=doc.text
                    # OCR is one call; subsequent classification uses no inferred facts.
                    from contracts.models import FactSet
                    facts=FactSet(case_id=name)
                else:
                    doc=SourceDocument(doc_id=name, kind='supplier_spec', text=text, sha256=hashlib.sha256(text.encode()).hexdigest(), received_at=datetime.now(timezone.utc))
                    facts=extract_documents([doc], case_id=name)
                result=classify_facts([doc], facts, case_id=name)
                row.update(facts={k:v.value for k,v in facts.facts.items()}, missing_facts=result.missing_facts, gate=result.gate, code=result.hts_code,
                           decision_trail=[dict(name=d.node_id,method=d.method,why=d.reasons) for d in result.decisions])
            except Exception:
                row['pipeline_error']='Source could not be processed.'
        row['calls']=client.calls[before:]
        rows.append(row)
        report=dict(provider=client.client.provider, model=client.client.model, thinking=os.environ.get('TT_LLM_THINKING'), provider_calls=len(client.calls), rows=rows)
        target=ROOT/'evidence/submission/live/live-2026-11-30.json'
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(json.dumps(report,indent=2),encoding='utf-8')
        target.with_suffix('.md').write_text('# Live evidence, 2026-11-30\n\nScan verifies OCR only; text rows use extraction, packs and gates.\n\n'+ '\n'.join(f"- {r['id']}: {r['calls']}; gate={r['gate']}." for r in rows),encoding='utf-8')
        print(name, row['calls'], row['gate'], flush=True)
    return 0
if __name__=='__main__': raise SystemExit(main())
