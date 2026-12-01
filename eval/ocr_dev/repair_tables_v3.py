"""Reproduce the pre-test correction of overlapping synthetic table rules."""
import hashlib
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1]))
from eval.ocr_dev.generate_v2 import synthetic, degrade


def repair():
    items = json.loads((ROOT / 'manifest-v2.json').read_text())
    (ROOT / 'items_v3').mkdir(exist_ok=True)
    k = 0
    for i, item in enumerate(items):
        if item['source'] != 'synthetic': continue
        if k % 3 == 2:
            image, truth = synthetic(k)
            assert truth == item['truth']
            data = degrade(image, item['degradation'], 51211+i)
            name = 'items_v3/' + item['id'] + ('.png' if data.startswith(b'\x89PNG') else '.jpg')
            (ROOT / name).write_bytes(data)
            item.update(file=name, sha256=hashlib.sha256(data).hexdigest())
        k += 1
    (ROOT / 'manifest-v3.json').write_text(json.dumps(items, indent=2))


if __name__ == '__main__': repair()
