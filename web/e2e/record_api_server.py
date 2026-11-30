"""Isolated FastAPI server for Card A9 workflow recording (port 8792, temp SQLite DB).

Only the LLM HTTP transport is replaced with a deterministic recorded response
(SIMULATED EXTRACTION). All tariff rules, gates, provenance checks, approvals,
role enforcement, versioned register, revert, and audit hash-chain verification
run through the real FastAPI + engine code.
"""
import io
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import uvicorn
from api.main import create_app
from engine import llm


def _span(doc: dict, quote: str) -> dict:
    start = doc['text'].index(quote)
    return {'doc_id': doc['doc_id'], 'start': start, 'end': start + len(quote), 'quote': quote}


def _extract_facts_for_doc(doc: dict) -> list[dict]:
    text = doc['text']
    facts: list[dict] = []

    def add(name: str, value, quote: str, conf: float = 0.96):
        if quote in text:
            facts.append({'name': name, 'value': value, 'confidence': conf, 'sources': [_span(doc, quote)]})

    # Category
    if 'T-shirt' in text:
        add('garment_category', 'T-shirt', 'T-shirt', 0.98)
    # Intended wearer
    if "Men's" in text:
        add('intended_wearer', 'men', "Men's", 0.97)
    # Fabric construction
    if 'knit' in text:
        add('fabric_construction', 'knit', 'knit', 0.98)
    # Fibre composition:
    # For the recording demo spec that mentions a superseded polyester draft typo,
    # the simulated extractor intentionally extracts the wrong clause ("100% polyester")
    # so the workflow demonstrates a real incorrect classification caught by the analyst.
    if '100% polyester' in text:
        add('fibre_composition', {'polyester': 100}, '100% polyester', 0.91)
    elif '100% cotton' in text:
        add('fibre_composition', {'cotton': 100}, '100% cotton', 0.98)

    # Booleans
    if 'bottom tightening: false' in text:
        add('bottom_tightening', False, 'bottom tightening: false', 0.99)
    if 'thermal: false' in text:
        add('thermal', False, 'thermal: false', 0.99)
    if 'all white: false' in text:
        add('all_white', False, 'all white: false', 0.99)
    elif 'all white: true' in text:
        add('all_white', True, 'all white: true', 0.99)

    # Declared customs value
    if 'USD 120' in text:
        add('declared_value_usd', 120, 'USD 120', 0.99)
    elif 'USD 100' in text:
        add('declared_value_usd', 100, 'USD 100', 0.99)

    return facts


def fake_record_transport(req, **kwargs):
    """Exercise real Anthropic adapter serialization without opening a network socket."""
    assert req.full_url == 'https://api.anthropic.com/v1/messages'
    assert req.get_header('X-api-key') == 'fake-record-key'
    assert req.get_header('Authorization') is None
    payload = json.loads(req.data)
    doc = json.loads(payload['messages'][0]['content'])['documents'][0]
    facts = _extract_facts_for_doc(doc)
    body = {
        'stop_reason': 'end_turn',
        'content': [{'type': 'text', 'text': json.dumps({'facts': facts})}],
    }
    return io.BytesIO(json.dumps(body).encode())


if __name__ == '__main__':
    port = int(os.environ.get('TT_RECORD_API_PORT', '8792'))
    ui_origin = os.environ.get('TT_CORS_ORIGINS', 'http://127.0.0.1:4182,http://localhost:4182')
    with tempfile.TemporaryDirectory(prefix='tt-record-browser-') as directory, patch.dict(
        os.environ,
        {
            'TT_LLM_PROVIDER': 'anthropic',
            'TT_LLM_MODEL': 'simulated-record-model',
            'ANTHROPIC_API_KEY': 'fake-record-key',
            'TT_CORS_ORIGINS': ui_origin,
        },
    ), patch.object(llm.request, 'urlopen', fake_record_transport):
        db_path = Path(directory) / 'record.sqlite3'
        uvicorn.run(create_app(db_path), host='127.0.0.1', port=port)
