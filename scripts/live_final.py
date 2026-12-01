"""Opt-in single-call diagnostics/fresh input evidence; six calls total, no retries.

Credentials must already be in GEMINI_API_KEY. The parent process bounds each
worker to 58 seconds, including connection, response reading and local work.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from urllib import request
from urllib.error import HTTPError
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
TARGET = ROOT / 'evidence/submission/live-final'
REPORT = TARGET / 'report.json'


def now():
    return datetime.now(timezone.utc).isoformat()


def sanitized_message(value):
    text = str(value)[:2000]
    key = os.environ.get('GEMINI_API_KEY', '')
    if key:
        text = text.replace(key, '[REDACTED]')
    text = re.sub(r'AIza[\w-]+', '[REDACTED]', text)
    text = re.sub(r'https?://\S+', '[URL REDACTED]', text)
    return text


def worker(args):
    from engine.llm import ProviderClient, LLMError, safe_enum
    from engine.extractor import extract_documents
    from engine.pipeline import classify_facts
    from contracts.models import SourceDocument
    report = json.loads(REPORT.read_text(encoding='utf-8'))
    row = report['calls'][-1]
    key = os.environ['GEMINI_API_KEY'].strip()
    original = request.urlopen

    def observed(req, **kwargs):
        body = json.loads(req.data)
        row['request_shape'] = {
            'top_level_fields': sorted(body),
            'generation_config': body.get('generationConfig'),
            'request_body_sha256': hashlib.sha256(req.data).hexdigest(),
        }
        # Schema is public, prompts contain only the saved public supplier excerpt.
        try:
            return original(req, **kwargs)
        except HTTPError as error:
            try:
                parsed = json.loads(error.read(65536)).get('error', {})
                row['provider_error'] = {
                    'http_status': error.code,
                    'status': safe_enum(parsed.get('status')),
                    'message': sanitized_message(parsed.get('message', '')),
                }
            finally:
                raise LLMError(kind='http', http_status=error.code,
                               provider_status=row.get('provider_error', {}).get('status')) from None

    class RecordedClient:
        def complete_json(self, **kwargs):
            try:
                output = ProviderClient('google', args.model, key).complete_json(**kwargs)
            except LLMError as error:
                row['diagnostic'] = error.diagnostic()
                raise
            row['provider_succeeded'] = True
            row['model_output'] = output
            return output

    started = time.monotonic()
    try:
        with patch('engine.llm.request.urlopen', observed):
            if args.phase == 'plain':
                body = {'contents': [{'parts': [{'text': 'Reply with the single word OK.'}]}],
                        'generationConfig': {'maxOutputTokens': 64}}
                req = request.Request(
                    'https://generativelanguage.googleapis.com/v1beta/models/' + args.model + ':generateContent',
                    data=json.dumps(body).encode(), method='POST',
                    headers={'Content-Type': 'application/json', 'x-goog-api-key': key})
                with observed(req, timeout=20) as response:
                    row['model_output'] = json.load(response)
                row['provider_succeeded'] = True
            elif args.phase == 'tiny':
                RecordedClient().complete_json(system='Return JSON only.', user='Return {"ok":true}.',
                    json_schema={'type': 'object', 'properties': {'ok': {'type': 'boolean'}}, 'required': ['ok']}, max_tokens=256)
            else:
                text = (TARGET / 'supplier-input.txt').read_text(encoding='utf-8')
                doc = SourceDocument(doc_id='ascolour-staple-5001-dec01', kind='supplier_spec',
                    text=text, sha256=hashlib.sha256(text.encode()).hexdigest(), received_at=datetime.now(timezone.utc))
                with patch('engine.extractor.get_llm', return_value=RecordedClient()):
                    facts = extract_documents([doc], case_id='live-final-dec01')
                result = classify_facts([doc], facts, case_id='live-final-dec01')
                row['document'] = doc.model_dump(mode='json')
                row['extracted_facts'] = facts.model_dump(mode='json')
                row['pipeline_result'] = result.model_dump(mode='json')
                row['all_accepted_quotes_exact'] = all(
                    doc.text[s.start:s.end] == s.quote
                    for fact in facts.facts.values() for s in fact.sources) if facts.facts else None
            row['status'] = 'provider_failed' if 'diagnostic' in row or 'provider_error' in row else 'completed'
    except LLMError as error:
        row['status'] = 'provider_failed'
        row['diagnostic'] = error.diagnostic()
    except Exception as error:
        row['status'] = 'failed'
        row['error_type'] = type(error).__name__  # no arbitrary exception text
    row['finished_at'] = now()
    row['latency_s'] = round(time.monotonic() - started, 3)
    report['status'] = row['status']
    REPORT.write_text(json.dumps(report, indent=2), encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase', choices=['plain', 'tiny', 'extract'], required=True)
    parser.add_argument('--model', choices=['gemini-3.8-flash', 'gemini-3.5-flash'], default='gemini-3.8-flash')
    parser.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        worker(args)
        return
    if not os.environ.get('GEMINI_API_KEY', '').strip():
        raise SystemExit('GEMINI_API_KEY is required.')
    TARGET.mkdir(parents=True, exist_ok=True)
    report = json.loads(REPORT.read_text(encoding='utf-8')) if REPORT.exists() else {
        'created_at': now(), 'provider': 'google', 'live': True, 'max_calls': 6, 'calls': []}
    if len(report['calls']) >= 6:
        raise SystemExit('Six-call budget exhausted.')
    report['calls'].append({'number': len(report['calls']) + 1, 'phase': args.phase,
        'model': args.model, 'started_at': now(), 'status': 'started', 'deadline_s': 58,
        'thinking': os.environ.get('TT_LLM_THINKING')})
    report['status'] = 'running'
    REPORT.write_text(json.dumps(report, indent=2), encoding='utf-8')
    try:
        subprocess.run([sys.executable, __file__, '--worker', '--phase', args.phase, '--model', args.model],
                       check=True, timeout=58, capture_output=True)
    except (subprocess.TimeoutExpired, subprocess.CalledProcessError) as error:
        report = json.loads(REPORT.read_text(encoding='utf-8'))
        report['calls'][-1].update(status='deadline' if isinstance(error, subprocess.TimeoutExpired) else 'worker_failed', finished_at=now())
        report['status'] = report['calls'][-1]['status']
        REPORT.write_text(json.dumps(report, indent=2), encoding='utf-8')
    row = json.loads(REPORT.read_text(encoding='utf-8'))['calls'][-1]
    print(json.dumps({k: row[k] for k in ('number', 'phase', 'model', 'status', 'provider_error', 'latency_s') if k in row}))


if __name__ == '__main__':
    main()
