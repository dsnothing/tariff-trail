"""Download full ruling texts from CBP CROSS, one ruling number at a time.

Usage:
    python data/scripts/fetch_rulings.py data/raw/cross_ruling_ids_apparel.txt data/raw/cross

Rules this script follows (do not change without the lead's approval):
- Only fetches ruling numbers that a person found through the public CROSS
  search page. It never guesses or enumerates ruling numbers, and it never
  calls the search API (which is protected by reCAPTCHA).
- Polite rate: one request every 1.5 seconds; stops after 5 errors in a row.
- Resumable: skips rulings already saved.
- Ruling text is untrusted data. It is saved as-is and never executed.
"""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

API = "https://rulings.cbp.gov/api/ruling/{}"
DELAY_S = 1.5
MAX_CONSECUTIVE_ERRORS = 5
HEADERS = {"User-Agent": "tariff-trail-research/0.1", "Accept": "application/json"}


def read_ids(path: Path) -> list[str]:
    ids: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            continue
        ids.extend(tok for tok in line.split() if tok)
    return ids


def main() -> int:
    ids_path, out_dir = Path(sys.argv[1]), Path(sys.argv[2])
    out_dir.mkdir(parents=True, exist_ok=True)
    log = (out_dir / "_fetch_log.tsv").open("a", encoding="utf-8")
    ids = read_ids(ids_path)
    done = skipped = failed = 0
    consecutive = 0
    for rid in ids:
        target = out_dir / f"{rid}.json"
        if target.exists():
            skipped += 1
            continue
        req = urllib.request.Request(API.format(rid), headers=HEADERS)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = resp.read()
            data = json.loads(body)
            target.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            log.write(f"{rid}\tok\n")
            done += 1
            consecutive = 0
        except urllib.error.HTTPError as e:
            log.write(f"{rid}\thttp_{e.code}\n")
            failed += 1
            consecutive = 0 if e.code == 404 else consecutive + 1
        except Exception as e:  # noqa: BLE001 - log and continue
            log.write(f"{rid}\terror\t{type(e).__name__}\n")
            failed += 1
            consecutive += 1
        log.flush()
        if consecutive >= MAX_CONSECUTIVE_ERRORS:
            print(f"Stopping: {consecutive} errors in a row (possible rate limit).")
            break
        time.sleep(DELAY_S)
    print(f"fetched={done} skipped_existing={skipped} failed={failed} total_ids={len(ids)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
