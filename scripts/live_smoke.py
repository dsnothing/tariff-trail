"""Explicit opt-in smoke: at most three provider requests; never logs credentials."""
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engine.llm import get_llm
from engine.ingest.document import ingest
from engine.extractor import extract_documents
from engine.pipeline import classify_facts
from contracts.models import FactSet, SourceDocument
import hashlib

def main():
    if not os.environ.get('TT_LLM_PROVIDER'): raise SystemExit('Set TT_LLM_PROVIDER to opt in.')
    client=get_llm()
    now=datetime.now(timezone.utc)
    root=Path(__file__).resolve().parents[1]
    rows=[]
    for mode in ('text','photo','scan'):
        start=time.monotonic(); row=dict(mode=mode,status='failed',facts={},rejected=[],abstained=[],gate=None)
        try:
            if mode=='text':
                text='Knit T-shirt. 100% cotton. USD 12.'
                doc=SourceDocument(doc_id='smoke',kind='supplier_spec',sha256=hashlib.sha256(text.encode()).hexdigest(),received_at=now,text=text)
                facts=extract_documents([doc],case_id='smoke')
                if any(c.name=='__extraction__' for c in facts.conflicts): raise ValueError()
            else:
                path=root/'tests/fixtures/ingestion'/('photo.png' if mode=='photo' else 'scanned.pdf')
                doc=ingest(path.read_bytes(),filename=path.name,client=client)
                # No second extraction call: these two probes verify ingestion only.
                facts=FactSet(case_id='smoke')
            result=classify_facts([doc],facts,case_id='smoke')
            row.update(status='ok',facts={k:v.value for k,v in facts.facts.items()},rejected=[c.name for c in facts.conflicts],abstained=result.missing_facts,gate=result.gate)
            if mode!='text':
                # Synthetic fixtures only, so the derived transcript is safe to record.
                row.update(transcript=doc.text,segments=[(s.kind,s.page) for s in doc.segments],derivation=doc.derivation.model_dump(mode='json') if doc.derivation else None)
        except Exception as error: row['error']=type(error).__name__+(': '+str(getattr(error,'message','')) if getattr(error,'message','') else '')
        row['latency_s']=round(time.monotonic()-start,3);rows.append(row)
    report=dict(provider=client.provider,model=client.model,vision_model=os.environ.get('TT_VISION_MODEL') or client.model,date=now.isoformat(),calls=rows)
    target=root/'eval/live'/('smoke-'+now.strftime('%Y-%m-%d')+'.json');target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(str(target))
    return 0 if all(r['status']=='ok' for r in rows) else 1
if __name__=='__main__': raise SystemExit(main())
