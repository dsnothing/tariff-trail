"""Exact excerpts from the locally archived official notes, with honest fallbacks."""
from pathlib import Path
from contracts.models import LegalRef

ROOT = Path(__file__).resolve().parents[2] / 'data/raw/notes'
# Markers refer to the archived USITC text, not supplier content.
SECTIONS = {
    'scope': [('ch61', '1. This chapter applies', '\n2.')],
    'garment_heading': [('ch61', '3. For the purposes', '\n10.')],
    'wearer': [('ch61', '6. For the purposes', '\n7.'), ('ch61', '9. Garments', '\n10.')],
    'fibre': [('section_xi', '2.\n(A) Goods', '\n3.'), ('section_xi', '2.\n(A) Products', '\nAdditional U.S.')],
    'subheading': [('ch61', '4. ', '\n6.')],
    'statistical_line': [('ch61', '3. For purposes of this chapter', '\n4.'), ('ch61', '6. For the purposes of statistical', None)],
}


def legal_refs(node):
    refs = []
    for doc, start, end in SECTIONS[node]:
        try:
            text = (ROOT / (doc + '.txt')).read_text(encoding='utf-8-sig')
            offset = text.index(start)
            stop = text.index(end, offset) if end else len(text)
            excerpt = text[offset:stop].strip()
            edition = next(line.removeprefix('Edition: ') for line in text.splitlines() if line.startswith('Edition: '))
            url = next(line.removeprefix('Source: ') for line in text.splitlines() if line.startswith('Source: '))
        except (OSError, ValueError, StopIteration):
            excerpt, edition, url = 'TODO: verify against data/raw/notes', 'Unverified notes', None
        refs.append(LegalRef(source=f'HTSUS {doc} notes', edition=edition, excerpt=excerpt, url=url))
    return refs
