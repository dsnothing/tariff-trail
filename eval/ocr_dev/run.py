"""Run only the builder's development set; never reads independent evaluation data."""
import hashlib
import json
from pathlib import Path
import statistics
import sys
import time
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engine.ingest.ocr import ocr_image, OcrUnavailable, status
from eval.ocr_dev.generate import generate, ROOT
from eval.ocr_dev.score import score, wilson


def run():
    manifest = ROOT / 'manifest.json'
    items = json.loads(manifest.read_text()) if manifest.exists() else generate()
    rows = []
    for item in items:
        data = (ROOT / item['file']).read_bytes()
        assert hashlib.sha256(data).hexdigest() == item['sha256']
        started = time.monotonic()
        try:
            result = ocr_image(data)
            row = dict(id=item['id'], degradation=item['degradation'], source=item['source'],
                       text=result.text, status=result.status, seconds=result.seconds, rotation=result.rotation,
                       notes=result.notes, available=True, **score(item['truth'],result.text,result.status))
        except OcrUnavailable as exc:
            row = dict(id=item['id'], degradation=item['degradation'], source=item['source'],
                       status=exc.reason, available=False, seconds=time.monotonic()-started, **score(item['truth'],'','error'))
        rows.append(row)
        print(item['id'], item['degradation'], row['passed'], round(row['f1'],3), row['missing_critical'], flush=True)
    passes = sum(r['passed'] for r in rows)
    times = sorted(r['seconds'] for r in rows)
    groups = {}
    for key in ('degradation','source'):
        groups[key] = {}
        for value in sorted({r[key] for r in rows}):
            selected = [r for r in rows if r[key] == value]
            group_times = sorted(r['seconds'] for r in selected)
            count = sum(r['passed'] for r in selected)
            groups[key][value] = dict(n=len(selected), passes=count, rate=count/len(selected),
                                     p50=statistics.median(group_times),
                                     p95=group_times[max(0, int(.95*len(group_times)+.999)-1)])
    summary = dict(n=len(rows), passes=passes, rate=passes/len(rows), wilson95=wilson(passes,len(rows)),
                   availability=sum(r['available'] for r in rows)/len(rows), p50=statistics.median(times),
                   p95=times[max(0, int(.95 * len(times) + .999) - 1)],
                   critical_recall=sum(r['critical_hits'] for r in rows)/sum(r['critical_count'] for r in rows),
                   mean_cer=statistics.mean(r['cer'] for r in rows), breakdown=groups, engine=status())
    (ROOT / 'results.json').write_text(json.dumps(dict(summary=summary,items=rows),indent=2),encoding='utf-8')
    print(json.dumps(summary,indent=2))


if __name__ == '__main__':
    run()
