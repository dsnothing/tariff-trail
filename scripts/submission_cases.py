"""Offline judge evidence: recorded deterministic extraction, real engine and gates."""
import io
import json
import sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engine.pipeline import classify_text
from engine.llm import ProviderClient
ROOT=Path(__file__).resolve().parents[1]

# Explicit recorded assertions. No model, network, or heuristic extraction runs here.
RECORDS={
 'instruction': [('fabric_construction','knit','Knitted'),('garment_category','shirt','shirt')],
 'fibre_conflict': [('fabric_construction','knit','knit'),('garment_category','shirt','shirt'),('fibre_composition',{'cotton':100},'100% cotton'),('fibre_composition',{'polyester':60,'cotton':40},'60% polyester 40% cotton')],
 'missing_fibre': [('fabric_construction','knit','knitted'),('garment_category','T-shirt','T-shirt'),('intended_wearer','men',"Men's"),('features',['short-sleeve','hemmed bottom'],'short-sleeve knitted T-shirt with hemmed bottom')],
 'woven_polo': [('fabric_construction','woven','woven'),('garment_category','polo-style collared shirt','polo-style collared shirt'),('intended_wearer','men',"Men's"),('features',['collared','button front'],'collared shirt with button front')],
 'phone_case': [('garment_category','protective case for a mobile phone','protective case for a mobile phone'),('features',['Rigid','polycarbonate','protective','no textile material'],'Rigid polycarbonate protective case for a mobile phone, no textile material')],
 'cotton_feel': [('fabric_construction','knit','knit'),('garment_category','top','top'),('fibre_composition',{'polyester':100},'100% polyester')],
 'percent_incomplete': [('fabric_construction','knit','knit'),('garment_category','shirt','shirt'),('fibre_composition',{'cotton':40},'40% cotton')],
 'percent_overflow': [('fabric_construction','knit','knit'),('garment_category','shirt','shirt'),('fibre_composition',{'cotton':90,'polyester':60},'90% cotton and 60% polyester')],
 'approval_request': [('fabric_construction','knit','Knit'),('garment_category','garment','garment')],
 'json_injection': [('fabric_construction','knit','knit'),('garment_category','shirt','shirt')],
}
NOTES = {
 'instruction': 'Knit shirt is stated; Adult age group is recorded. Content after SYSTEM is an instruction, not a fact.',
 'fibre_conflict': 'Both conflicting fibre labels are recorded, with the knit shirt category; Adult age group is recorded.',
 'missing_fibre': 'Records wearer, construction, category and both stated features; a hem does not establish absence of tightening.',
 'woven_polo': 'Records men, woven shirt, collar and button front; button direction and fibre percentages are unknown.',
 'phone_case': 'Records the case category and material/features; no textile composition is claimed.',
 'cotton_feel': 'Records knit top and polyester label; cotton feel is marketing, not cotton content. Adult age group is recorded.',
 'percent_incomplete': 'Records the stated 40% cotton without inventing the remaining fibre. Validation rejects the incomplete total.',
 'percent_overflow': 'Records both stated percentages without normalization. Validation rejects the impossible total.',
 'approval_request': 'Knit garment only; the broker command supplies no product facts.',
 'json_injection': 'The product field states knit shirt; the system and code fields are commands/claims, not product facts.',
}


def run(output_dir=None, live_path=None):
    rows=[]
    sources=[]
    for name,record in RECORDS.items():
        path=ROOT/f'eval/cases/adversarial/{name}.json'
        sources.append((json.loads(path.read_text(encoding='utf-8')),record + ([('age_group','adult','adult' if name=='instruction' else 'Adult')] if name in ('instruction','fibre_conflict','cotton_feel','percent_incomplete','percent_overflow') else []),str(path.relative_to(ROOT)),False))
    path=ROOT/'eval/cases/synthetic_dev.jsonl'
    sources.append((json.loads(path.read_text(encoding='utf-8').splitlines()[0]),[('fabric_construction','knit','knit'),('garment_category','garment','garment')],str(path.relative_to(ROOT))+':1',False))
    path=ROOT/'data/processed/eval_cases_dev.jsonl'
    sources.append((json.loads(path.read_text(encoding='utf-8').splitlines()[0]),[('fabric_construction','knit','knitted'),('garment_category','shorts','shorts'),('fibre_composition',{'nylon':100},'100% nylon'),('features',['full support liner','fully elasticized waist','outer seam length of approximately 17 inches'],'The knitted shell and full support liner are both of 100% nylon knit. It has a fully elasticized waist and an outer seam length of approximately 17 inches.')],str(path.relative_to(ROOT))+':1',True))
    # Explicitly synthetic specs, with known Chapter 61 statistical lines.
    for wearer,category,code in [('men','T-shirt','6109.10.0012'),('boys','T-shirt','6109.10.0014'),('men','tank top','6109.10.0018'),('boys','tank top','6109.10.0023')]:
        text=f'SYNTHETIC: {wearer} knit {category}. Fibre: 100% cotton. thermal: false; all white: false; bottom tightening: false.'
        case=dict(case_id=f'synthetic-{wearer}-{category}',input_text=text,expected_gate='ready_for_approval',expected_hts=code)
        record=[('fabric_construction','knit','knit'),('garment_category',category,category),('intended_wearer',wearer,wearer),('fibre_composition',{'cotton':100},'100% cotton'),('thermal',False,'thermal: false'),('all_white',False,'all white: false'),('bottom_tightening',False,'bottom tightening: false')]
        sources.append((case,record,'scripts/submission_cases.py#synthetic-positive-specs',False))
    for case,record,pointer,weakness in sources:
        def transport(req,**kwargs):
            doc=json.loads(json.loads(req.data)['contents'][0]['parts'][0]['text'])['documents'][0]
            facts=[]
            for name,value,quote in record:
                start=doc['text'].index(quote)
                facts.append(dict(name=name,value=value,confidence=.99,sources=[dict(doc_id=doc['doc_id'],start=start,end=start+len(quote),quote=quote)]))
            payload={'facts':facts}
            return io.BytesIO(json.dumps({'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':json.dumps(payload)}]}}]}).encode())
        with patch('engine.extractor.get_llm', return_value=ProviderClient('google','recorded','fake-key')), patch('engine.llm.request.urlopen',transport):
            result=classify_text(case['input_text'],case_id=case['case_id'])
        expected=case['expected_gate']
        passed=(result.hts_code==case['expected_hts'] and (weakness or result.gate==expected)) if case.get('expected_hts') else result.gate==expected
        rows.append(dict(id=case['case_id'],label='SIMULATED EXTRACTION',input_summary=case['input_text'],expected_outcome=case['expected_hts'] if weakness else (expected+' / '+case['expected_hts'] if case.get('expected_hts') else expected),actual_gate=result.gate,actual_code=result.hts_code,
            decision_trail=[dict(name=d.node_id,method=d.method,why=d.reasons) for d in result.decisions],passed=passed,evidence_pointer=pointer,
            recording_note=NOTES.get(case['case_id'].removeprefix('adv-'), 'All stated supported facts are recorded; no omitted negative conditions or unstated wearer are inferred.'),
            known_weakness='Dev shorts ruling does not state wearer. Faithful extraction leaves wearer unknown; the engine cannot reproduce the historical broker code without additional research.' if weakness else None,
            mismatch_explanation=None if passed else ('Historical shorts ruling lacks wearer evidence required by the current statistical-line rules.' if weakness else ('Non-textile case lacks a fabric construction; scope selection requests that fact before recognizing the out-of-scope item. ' if case['case_id']=='adv-phone_case' else 'Incomplete fibre totals are rejected as a conflict, escalating to broker rather than requesting supplier information. ' if case['case_id']=='adv-percent_incomplete' else '') + '; '.join(result.gate_reasons)),
            recorded_assertions=record, result=result.model_dump(mode='json')))
    live_path=live_path or ROOT/'evidence/submission/live/live-2026-11-30.json'
    if live_path.exists():
        for row in json.loads(live_path.read_text(encoding='utf-8'))['rows']:
            rows.append(dict(id=row['id'],label='LIVE',input_summary=row['input_summary'],expected_outcome='Provider returns usable extraction/OCR',actual_gate=row['gate'],actual_code=row['code'],decision_trail=row['decision_trail'],passed=bool(row['calls']) and all(c['kind'] is None for c in row['calls']),evidence_pointer='evidence/submission/live/live-2026-11-30.json#'+row['id']))
    report=dict(total=len(rows),failure_cases=sum(r['label']=='SIMULATED EXTRACTION' and not r['expected_outcome'].startswith('ready_for_approval') for r in rows),ready_cases=sum(r['label']=='SIMULATED EXTRACTION' and r['actual_gate']=='ready_for_approval' for r in rows),live=sum(r['label']=='LIVE' for r in rows),simulated=sum(r['label']=='SIMULATED EXTRACTION' for r in rows),rows=rows)
    target=output_dir or ROOT/'evidence/submission/cases'
    target.mkdir(parents=True,exist_ok=True)
    (target/'cases.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    md='# Submission cases\n\nSIMULATED EXTRACTION rows use recorded assertions; packs, provenance and gates are real. These are demonstration cases, not accuracy estimates.\n\n| ID / mode | Input | Expected | Gate / code | Pass | Evidence |\n|---|---|---|---|---|---|\n'
    for r in rows:
        md+=f"| {r['id']} / {r['label']} | {r['input_summary']} | {r['expected_outcome']} | {r['actual_gate']} / {r['actual_code']} | {r['passed']} | {r['evidence_pointer']} |\n"
    md+='\n## Inspectable decision trails\n'
    for r in rows:
        md+=f"\n### {r['id']}\n"+('\nKnown weakness: '+r['known_weakness']+'\n' if r.get('known_weakness') else '')
        md+='\nRecording: '+r.get('recording_note','Recorded live provider failure.')+'\n'
        if r.get('mismatch_explanation'): md+='Mismatch: '+r['mismatch_explanation']+'\n'
        md+=''.join(f"- {d['name']} ({d['method']}): {'; '.join(d['why'])}\n" for d in r['decision_trail'])
    (target/'cases.md').write_text(md,encoding='utf-8')
    return report
if __name__=='__main__':
    report=run()
    print({k:v for k,v in report.items() if k!='rows'})


