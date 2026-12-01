"""DEV-only: run an engine checkout (argv[1]) on the frozen dev test split; network blocked."""
import sys, json, hashlib, socket, time
from pathlib import Path
eng_root, dev, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
def blocked(*a, **k): raise RuntimeError('net')
socket.socket.connect = blocked; socket.socket.connect_ex = blocked; socket.create_connection = blocked; socket.getaddrinfo = blocked
sys.path.insert(0, str(eng_root))
from engine.ingest.ocr import ocr_image, OcrUnavailable
sys.path.insert(0, str(dev.parents[1]))
import importlib.util
spec = importlib.util.spec_from_file_location('devscore', dev / 'score.py'); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
import engine.ingest.ocr as o; print('engine file', o.__file__)
if len(sys.argv) > 4 and sys.argv[4] == 'noreread': o._reread_lines = lambda p, l, d: (chr(10).join(t for t, b in l), 0)
items = [i for i in json.loads((dev / 'manifest-v3.json').read_text()) if i['split'] == 'test']
rows = []
for it in items:
    data = (dev / it['file']).read_bytes(); assert hashlib.sha256(data).hexdigest() == it['sha256']
    t = time.monotonic()
    try:
        r = ocr_image(data); s = m.score(it['truth'], r.text, r.status); ok = True
    except OcrUnavailable as e:
        s = m.score(it['truth'], '', 'error'); ok = False
    rows.append(dict(id=it['id'], source=it['source'], available=ok, seconds=time.monotonic()-t, **s))
    print(it['id'], rows[-1]['passed'], flush=True)
out.write_text(json.dumps(rows, indent=1))
print('passes', sum(r['passed'] for r in rows), '/', len(rows), 'avail', sum(r['available'] for r in rows))
