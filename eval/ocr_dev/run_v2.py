"""Frozen builder split measurement; blocks Python networking before engine import."""
import argparse
import hashlib
import json
from pathlib import Path
import socket
import statistics
import sys
import time

sys.stdout.reconfigure(encoding='utf-8')
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1]))


def blocked(*args, **kwargs):
    raise RuntimeError('Network forbidden during OCR measurement')


socket.socket.connect = blocked
socket.socket.connect_ex = blocked
socket.create_connection = blocked
socket.getaddrinfo = blocked

from engine.ingest.ocr import ocr_image, OcrUnavailable, status
from engine.ingest import ocr
from eval.ocr_dev.score import score, wilson


def rapid_engine():
    import rapidocr
    from rapidocr import RapidOCR
    path = Path(rapidocr.__file__).parent / 'models'
    names = ('PP-OCRv6_det_small.onnx', 'ch_ppocr_mobile_v2.0_cls_mobile.onnx', 'PP-OCRv6_rec_small.onnx')
    assert all((path / name).is_file() for name in names), 'No runtime model downloads permitted'
    return RapidOCR(params={
        'Det.model_path': str(path / names[0]), 'Cls.model_path': str(path / names[1]),
        'Rec.model_path': str(path / names[2]), 'Global.log_level': 'error',
        'EngineConfig.onnxruntime.intra_op_num_threads': 2,
        'EngineConfig.onnxruntime.inter_op_num_threads': 1,
    })


def summarize(rows):
    n = len(rows); passes = sum(r['passed'] for r in rows)
    times = sorted(r['seconds'] for r in rows)
    return dict(n=n, passes=passes, rate=passes/n, wilson95=wilson(passes, n),
                availability=sum(r['available'] for r in rows)/n, mean_cer=statistics.mean(r['cer'] for r in rows),
                critical_recall=sum(r['critical_hits'] for r in rows)/max(1,sum(r['critical_count'] for r in rows)),
                p50=statistics.median(times), p95=times[max(0, int(.95*n+.999)-1)])


def run():
    parser = argparse.ArgumentParser()
    parser.add_argument('--split', choices=('train', 'test'), required=True)
    parser.add_argument('--engine', choices=('windows', 'rapid', 'current'), default='current')
    parser.add_argument('--out', required=True)
    parser.add_argument('--limit', type=int)
    args = parser.parse_args()
    manifest = ROOT / 'manifest-v3.json'
    items = [i for i in json.loads(manifest.read_text()) if i['split'] == args.split]
    if args.limit: items = items[:args.limit]
    rapid = rapid_engine() if args.engine == 'rapid' else None
    if args.engine == 'windows':
        ocr._reread_lines = lambda pixels, lines, deadline: ('\n'.join(t for t, box in lines), 0)
    candidates = []
    original_candidates = ocr._line_candidates
    def trace_candidates(pixels, lines, deadline):
        result = original_candidates(pixels, lines, deadline)
        candidates[:] = [dict(native=line[0], alternative=value[0], confidence=value[1])
                         for line, value in zip(lines, result)]
        return result
    if args.split == 'train':
        ocr._line_candidates = trace_candidates
    rows = []
    for item in items:
        candidates.clear()
        data = (ROOT / item['file']).read_bytes()
        assert hashlib.sha256(data).hexdigest() == item['sha256']
        assert hashlib.sha256(item['truth'].encode()).hexdigest() == item['truth_sha256']
        start = time.monotonic()
        row = dict(id=item['id'], source=item['source'], degradation=item['degradation'])
        try:
            if rapid:
                result = rapid(data)
                text = '\n'.join(result.txts or ())
                state = 'ok' if text else 'unreadable'
                row.update(confidences=list(result.scores or ()), engine='rapidocr')
            else:
                result = ocr_image(data)
                text, state = result.text, result.status
                row.update(engine=result.engine, notes=result.notes, rotation=result.rotation)
            seconds = time.monotonic()-start
            row.update(text=text, status=state, available=True, **score(item['truth'], text, state))
        except OcrUnavailable as exc:
            seconds = time.monotonic()-start
            row.update(text='', status=exc.reason, available=False, **score(item['truth'], '', 'error'))
        row['seconds'] = seconds
        if candidates: row['line_candidates'] = candidates.copy()
        rows.append(row)
        print(item['id'], row['passed'], round(row['f1'], 3), row['missing_critical'], round(row['seconds'], 2), flush=True)
        # Preserve evidence even if a later native engine fails.
        (ROOT / args.out).write_text(json.dumps(dict(items=rows), indent=2), encoding='utf-8')
    summary = summarize(rows)
    summary['breakdown'] = {key: {value: summarize([r for r in rows if r[key] == value])
                                  for value in sorted({r[key] for r in rows})} for key in ('source', 'degradation')}
    summary.update(split=args.split, engine=args.engine, windows=status(), network_blocked=True,
                   manifest_sha256=hashlib.sha256(manifest.read_bytes()).hexdigest())
    (ROOT / args.out).write_text(json.dumps(dict(summary=summary, items=rows), indent=2), encoding='utf-8')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    run()
