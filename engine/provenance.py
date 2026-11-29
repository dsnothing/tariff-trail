"""Evidence rules shared by extraction and non-human revalidation."""
OBSERVABLE={'garment_category','front_closure','features','sleeveless','pockets_below_waist','all_white','corduroy','blue_denim','bottom_tightening'}
def segment(span,docs):
    doc=next((d for d in docs if d.doc_id==span.doc_id),None)
    if not doc: return None
    if not doc.segments: return 'text',None
    matches=[s for s in doc.segments if s.start<=span.start<span.end<=s.end]
    if len(matches)!=1 or matches[0].kind=='limitation': return None
    return matches[0].kind,matches[0].page

def apply(fact,docs):
    sources=[segment(s,docs) for s in fact.sources]
    if not sources or any(s is None for s in sources): return False
    if any(kind=='observation' for kind,page in sources):
        if fact.name not in OBSERVABLE or (fact.value is False and fact.name not in ('sleeveless','all_white')):
            fact.sources=[span for span,source in zip(fact.sources,sources) if source[0]!='observation']
            sources=[source for source in sources if source[0]!='observation']
            if not sources: return False
    machine=[s for s in sources if s[0] in ('ocr','visible_text','observation')]
    if machine:
        fact.confidence=min(fact.confidence,.75)
        kind,page=machine[0]
        label=f'scanned page {page}' if kind=='ocr' else 'product photo'
        note=f'Machine-read from {label}; verify against the original.'
        if note not in (fact.note or ''): fact.note=((fact.note+' ') if fact.note else '')+note
    return True
