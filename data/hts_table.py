"""Read the official USITC export without discarding unnumbered ancestors."""
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable
import json
import re
from contracts import normalize_hts

RAW = Path(__file__).parent / 'raw' / 'hts'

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
    rows = []
    dates = []
    for chapter in chapters:
        path = RAW / f'hts_ch{chapter}.json'
        dates.append(datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).date().isoformat())
        for i, raw in enumerate(json.loads(path.read_text(encoding='utf-8'))):
            code = normalize_hts(raw['htsno']) if raw['htsno'] else ''
            rows.append(HtsRow(code, int(raw['indent']), raw['description'],
                               raw.get('general') or '', raw.get('units') or [], f'{chapter}:{i}'))
    return HtsTable(rows, f"HTSUS export {', '.join(sorted(set(dates)))} (hts.usitc.gov)")
