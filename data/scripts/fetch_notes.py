"""Refresh plain text notes from the official USITC current release."""
from pathlib import Path
from html.parser import HTMLParser
from datetime import datetime, timezone
from urllib.request import urlopen
import json

ROOT = Path(__file__).resolve().parents[1] / 'raw' / 'notes'
BASE = 'https://hts.usitc.gov/reststop/'

class Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
    def handle_starttag(self, tag, attrs):
        if tag in ('div', 'li', 'br'):
            self.parts.append('\n')
    def handle_data(self, data):
        self.parts.append(data)

def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    release = json.loads(urlopen(BASE + 'currentRelease').read())
    (ROOT / 'release.json').write_text(json.dumps(release, indent=2), encoding='utf-8')
    date = datetime.now(timezone.utc).date().isoformat()
    for name, endpoint in [('section_xi','getSectionNotes?doc=61'), ('ch61','getChapterNotes?doc=61'),
                           ('ch62','getChapterNotes?doc=62'), ('ch64','getChapterNotes?doc=64')]:
        url = BASE + endpoint
        raw = urlopen(url).read().decode()
        parser = Text(); parser.feed(raw)
        text = '\n'.join(x.strip() for x in ''.join(parser.parts).splitlines() if x.strip())
        if name == 'section_xi':
            assert 'SECTION XI' in text and 'Subheading' in text
        assert len(text) > 1000
        (ROOT / (name+'.html')).write_text(raw, encoding='utf-8')
        (ROOT / (name+'.txt')).write_text(f'Source: {url}\nEdition: {release["description"]}\nRetrieved: {date}\n\n{text}\n', encoding='utf-8')

    # GRI is supplied as an official PDF rather than the notes HTML service.
    from urllib.parse import urlencode
    from pypdf import PdfReader
    url = BASE + 'file?' + urlencode({'release': release['name'], 'filename': 'General Rules of Interpretation'})
    pdf = ROOT / 'gri.pdf'
    pdf.write_bytes(urlopen(url).read())
    text = '\n'.join(page.extract_text() for page in PdfReader(pdf).pages)
    assert 'GENERAL RULES OF INTERPRETATION' in text
    assert 'ADDITIONAL U.S. RULES OF INTERPRETATION' in text
    (ROOT / 'gri.txt').write_text(f'Source: {url}\nEdition: {release["description"]}\nRetrieved: {date}\n\n{text}\n', encoding='utf-8')

if __name__ == '__main__': main()
