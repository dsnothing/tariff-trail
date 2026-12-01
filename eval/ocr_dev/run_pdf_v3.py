"""Held-out full-page scanned-PDF ingestion, using the same frozen engine."""
from io import BytesIO
import hashlib
import json
from pathlib import Path
import sys
import time
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from eval.ocr_dev.run_v2 import ROOT, summarize  # also blocks networking
from eval.ocr_dev.score import score
from engine.ingest import IngestError
from engine.ingest.pdf import extract
from PIL import Image


def run():
    rows = []
    target = ROOT / 'scanned_pdf_v3'
    target.mkdir(exist_ok=True)
    items = [i for i in json.loads((ROOT / 'manifest-v3.json').read_text())
             if i['split'] == 'test' and i['source'] == 'real-document-derived'][:8]
    for item in items:
        data = (ROOT / item['file']).read_bytes()
        assert hashlib.sha256(data).hexdigest() == item['sha256']
        with Image.open(BytesIO(data)) as image:
            out = BytesIO()
            image.convert('RGB').save(out, format='PDF', resolution=150.)
        scanned = out.getvalue()
        (target / (item['id'] + '.pdf')).write_bytes(scanned)
        row = dict(id=item['id'], source=item['source'], degradation=item['degradation'],
                   input_sha256=hashlib.sha256(scanned).hexdigest())
        start = time.monotonic()
        try:
            result = extract(scanned)
            seconds = time.monotonic()-start
            text = '\n'.join(result['text'][s['start']:s['end']] for s in result['segments'] if s['kind'] == 'ocr')
            row.update(available=True, seconds=seconds, text=text, status='ok' if text else 'unreadable',
                       derivation=result['derivation'], **score(item['truth'], text, 'ok' if text else 'unreadable'))
        except IngestError as exc:
            row.update(available=False, seconds=time.monotonic()-start, text='', status=exc.status,
                       **score(item['truth'], '', 'error'))
        rows.append(row)
        print(item['id'], row['passed'], row['seconds'], flush=True)
    report = dict(summary=summarize(rows), items=rows, network_blocked=True,
                  scope='Eight preselected real held-out page images embedded into image-only PDFs at 150 dpi')
    (ROOT / 'test-pdf-v3.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report['summary'], indent=2))


if __name__ == '__main__': run()
