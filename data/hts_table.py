"""Read the official USITC export without discarding unnumbered ancestors."""
from dataclasses import dataclass
import hashlib
from pathlib import Path
from typing import Iterable
import json
import re
from contracts import normalize_hts

RAW = Path(__file__).parent / 'raw' / 'hts'
SUPPORTED_CHAPTERS = ('61', '62', '64')

@dataclass
class HtsRow:
    htsno: str
    indent: int
    description: str
    general: str
    units: list[str]
    internal_id: str

class HtsTable:
    def __init__(self, rows: list[HtsRow], edition: str):
        self.edition = edition
        self.rows = rows
        self._codes = {r.htsno: r for r in rows if r.htsno}
        self._parents: dict[str, HtsRow | None] = {}
        stack: list[HtsRow] = []
        for row in rows:
            while stack and stack[-1].indent >= row.indent:
                stack.pop()
            self._parents[row.internal_id] = stack[-1] if stack else None
            stack.append(row)

    def get(self, htsno: str) -> HtsRow | None:
        try:
            return self._codes.get(normalize_hts(htsno))
        except ValueError:
            return None

    def children(self, htsno: str) -> list[HtsRow]:
        """Return all 10-digit statistical descendants, in export order.

        Six-digit subheadings may be implicit in the export (6109.10 has
        only an eight-digit row). Prefix lookup supports those as well.
        """
        try:
            prefix = re.sub(r'\D', '', normalize_hts(htsno))
        except ValueError:
            return []
        return [r for r in self.rows if len(re.sub(r'\D', '', r.htsno)) == 10
                and re.sub(r'\D', '', r.htsno).startswith(prefix)
                and re.sub(r'\D', '', r.htsno) != prefix]

    def effective_rate(self, htsno: str) -> str:
        row = self.get(htsno)
        while row:
            if row.general:
                return row.general
            row = self._parents[row.internal_id]
        return ''

    def lineage(self, htsno: str) -> list[str]:
        row = self.get(htsno)
        result = []
        while row:
            result.append(row.description)
            row = self._parents[row.internal_id]
        return result[::-1]


def load_table(chapters: Iterable[str] = ('61', '62', '64')) -> HtsTable:
    """Load selected rows, retaining the identity of the full tracked snapshot.

    The exports carry no verified release identifier. The manifest explicitly
    records that limit; notes from a named release cannot date these tables.
    Fail closed if downloaded bytes no longer match the reviewed manifest.
    """
    manifest = json.loads((RAW / 'manifest.json').read_text(encoding='utf-8'))
    if manifest['chapters'] != list(SUPPORTED_CHAPTERS):
        raise ValueError('HTS manifest must cover all supported chapters')
    # Git may check text out as CRLF on Windows. Hash canonical LF bytes so a
    # platform's checkout convention does not change the snapshot identity.
    contents = {chapter: (RAW / f'hts_ch{chapter}.json').read_bytes().replace(b'\r\n', b'\n')
                for chapter in SUPPORTED_CHAPTERS}
    hashes = {f'hts_ch{chapter}.json': hashlib.sha256(content).hexdigest()
              for chapter, content in contents.items()}
    if hashes != manifest['files_sha256']:
        raise ValueError('HTS content differs from tracked manifest; review snapshot provenance')
    digest = hashlib.sha256(json.dumps(hashes, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    release = manifest['release']
    if release['status'] != 'not_verified' or release['identifier'] is not None:
        raise ValueError('Named HTS release requires separate verification before use')
    edition = f'HTSUS content-addressed snapshot sha256:{digest} (hts.usitc.gov)'
    rows = []
    for chapter in chapters:
        for i, raw in enumerate(json.loads(contents[chapter])):
            code = normalize_hts(raw['htsno']) if raw['htsno'] else ''
            rows.append(HtsRow(code, int(raw['indent']), raw['description'],
                               raw.get('general') or '', raw.get('units') or [], f'{chapter}:{i}'))
    return HtsTable(rows, edition)
