"""Latency-only large-page check. No tuning or ground-truth-based selection."""
from io import BytesIO
import json
import statistics
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from eval.ocr_dev.run_v2 import ROOT
from engine.ingest.ocr import ocr_image, OcrUnavailable
from PIL import Image


def run():
    items = [i for i in json.loads((ROOT / 'manifest-v3.json').read_text())
             if i['split'] == 'train' and i['source'] == 'real-document-derived'][2:8]
    rows = []
    for item in items:
        with Image.open(ROOT / item['file']) as image:
            scale = 2500/max(image.size)
            image = image.resize((round(image.width*scale), round(image.height*scale)), Image.Resampling.LANCZOS)
            out = BytesIO(); image.save(out, format='PNG')
        try:
            result = ocr_image(out.getvalue())
            row = dict(id=item['id'], available=True, status=result.status, seconds=result.seconds,
                       size=image.size, engine=result.engine)
        except OcrUnavailable as exc:
            row = dict(id=item['id'], available=False, status=exc.reason, size=image.size)
        rows.append(row); print(row, flush=True)
    times = sorted(r['seconds'] for r in rows if r['available'])
    report = dict(n=len(rows), available=sum(r['available'] for r in rows), items=rows,
                  p50=statistics.median(times), p95=times[-1], network_blocked=True,
                  scope='Latency only, six training real-document pages resized to exactly 2500 px long edge')
    (ROOT / 'stress-2500-v3.json').write_text(json.dumps(report, indent=2))


if __name__ == '__main__': run()
