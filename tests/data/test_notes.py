from pathlib import Path


def test_official_notes_are_complete_and_attributed():
    root = Path(__file__).resolve().parents[2] / 'data' / 'raw' / 'notes'
    for name in ('section_xi','ch61','ch62','ch64','gri'):
        text = (root / (name+'.txt')).read_text(encoding='utf-8')
        assert text.startswith('Source: https://hts.usitc.gov/')
        assert 'Edition: 2026 HTS Revision 23' in text
        assert 'Retrieved:' in text
        assert len(text) > 1000
    assert 'Subheading Notes' in (root/'section_xi.txt').read_text(encoding='utf-8')
    for chapter in ('61','62','64'):
        assert 'Additional U.S.' in (root/f'ch{chapter}.txt').read_text(encoding='utf-8')
    assert 'ADDITIONAL U.S. RULES OF INTERPRETATION' in (root/'gri.txt').read_text(encoding='utf-8')
