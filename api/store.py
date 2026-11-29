"""SQLite transactions and canonical SHA-256 audit serialization."""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3

from contracts.models import AuditEvent


def now():
    return datetime.now(timezone.utc)


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)


def event_hash(event):
    return hashlib.sha256(encode({k: v for k, v in event.items() if k != 'hash'}).encode()).hexdigest()


class Store:
    def __init__(self, path):
        self.path = str(path)

    @contextmanager
    def transaction(self):
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path, timeout=30)
        db.row_factory = sqlite3.Row
        try:
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE IF NOT EXISTS blobs (sha256 TEXT PRIMARY KEY, data BLOB NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS cases (id TEXT PRIMARY KEY, revision INTEGER NOT NULL, body TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS register (sku TEXT NOT NULL, version INTEGER NOT NULL, body TEXT NOT NULL, PRIMARY KEY(sku, version))')
            db.execute('CREATE TABLE IF NOT EXISTS audit (seq INTEGER PRIMARY KEY, body TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS audit_head (id INTEGER PRIMARY KEY CHECK(id=1), seq INTEGER NOT NULL, hash TEXT NOT NULL)')
            db.execute("INSERT OR IGNORE INTO audit_head VALUES (1, 0, '')")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def audit(self, db, actor, event_type, case_id=None, **details):
        head = db.execute('SELECT seq, hash FROM audit_head WHERE id=1').fetchone()
        event = AuditEvent(seq=head['seq'] + 1, ts=now(), actor=actor, event_type=event_type,
                           case_id=case_id, details=details, prev_hash=head['hash'], hash='').model_dump(mode='json')
        event['hash'] = event_hash(event)
        db.execute('INSERT INTO audit VALUES (?, ?)', (event['seq'], encode(event)))
        db.execute('UPDATE audit_head SET seq=?, hash=? WHERE id=1', (event['seq'], event['hash']))

    def verify(self, db):
        seq, previous = 1, ''
        for row in db.execute('SELECT seq, body FROM audit ORDER BY seq'):
            try:
                event = json.loads(row['body'])
                AuditEvent.model_validate(event)
                valid = (row['seq'] == seq == event['seq'] and event['prev_hash'] == previous
                         and event['hash'] == event_hash(event))
            except (ValueError, TypeError, KeyError):
                valid = False
            if not valid:
                return {'ok': False, 'first_bad_seq': seq}
            previous = event['hash']
            seq += 1
        head = db.execute('SELECT seq, hash FROM audit_head WHERE id=1').fetchone()
        if head['seq'] != seq - 1 or head['hash'] != previous:
            return {'ok': False, 'first_bad_seq': seq}
        return {'ok': True, 'first_bad_seq': None}
