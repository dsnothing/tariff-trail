"""Synchronous JSON adapters. Configuration is environment-only; no request logging.

Wire formats: developers.openai.com/api/docs/guides/structured-outputs,
platform.claude.com/docs/en/api/messages/create,
ai.google.dev/gemini-api/docs/structured-output. No automatic retries or fallback.
"""
import base64
import json
import os
import time
import socket
from urllib.error import HTTPError, URLError
from typing import Protocol
from urllib import request
from urllib.parse import quote


def timeout_s() -> float:
    """TT_LLM_TIMEOUT_S, default 30 s, bounded to 5-180 s (vision calls can be slow)."""
    try:
        value = float(os.environ.get('TT_LLM_TIMEOUT_S', '30'))
    except ValueError:
        value = 30.0
    return min(180.0, max(5.0, value))


class LLMError(RuntimeError):
    """Safe public error, without credentials or provider response bodies."""
    def __init__(self, message=None, *, kind='config', http_status=None,
                 provider_status=None, finish_reason=None, latency_s=None):
        super().__init__('LLM request failed or returned incomplete/invalid JSON.')
        self.kind = kind
        self.http_status = http_status
        self.provider_status = provider_status
        self.finish_reason = finish_reason
        self.latency_s = latency_s

    def diagnostic(self):
        return {name: getattr(self, name) for name in
                ('kind', 'http_status', 'provider_status', 'finish_reason', 'latency_s')}


def safe_enum(value):
    # Provider text is untrusted: accept only known protocol enum values.
    allowed = {'UNAVAILABLE', 'INVALID_ARGUMENT', 'RESOURCE_EXHAUSTED', 'NOT_FOUND',
               'PERMISSION_DENIED', 'UNAUTHENTICATED', 'INTERNAL', 'DEADLINE_EXCEEDED',
               'STOP', 'MAX_TOKENS', 'SAFETY', 'RECITATION', 'OTHER', 'stop', 'length',
               'end_turn', 'max_tokens', 'content_filter'}
    return value if isinstance(value, str) and value in allowed else None



class LLMClient(Protocol):
    def complete_json(self, *, system: str, user: str, json_schema: dict,
                      max_tokens: int = 2000, images: list[tuple[str, bytes]] | None = None) -> dict: ...


class ProviderClient:
    def __init__(self, provider, model, key):
        self.provider, self.model, self._key = provider, model, key

    def complete_json(self, *, system: str, user: str, json_schema: dict,
                      max_tokens: int = 2000, images: list[tuple[str, bytes]] | None = None) -> dict:
        encoded = [(mime, base64.b64encode(data).decode('ascii')) for mime, data in (images or [])]
        model = (os.environ.get('TT_VISION_MODEL', '').strip() or self.model) if images else self.model
        headers = {'Content-Type': 'application/json'}
        if self.provider == 'openai':
            url = 'https://api.openai.com/v1/chat/completions'
            headers['Authorization'] = 'Bearer ' + self._key
            body = dict(model=model, max_completion_tokens=max_tokens,
                        messages=[{'role': 'system', 'content': system}, {'role': 'user', 'content': ([{'type': 'text', 'text': user}] + [{'type': 'image_url', 'image_url': {'url': 'data:' + mime + ';base64,' + data}} for mime, data in encoded]) if images else user}],
                        response_format={'type': 'json_schema', 'json_schema': {
                            'name': 'extraction', 'schema': json_schema, 'strict': False}})
        elif self.provider == 'anthropic':
            url = 'https://api.anthropic.com/v1/messages'
            headers.update({'x-api-key': self._key, 'anthropic-version': '2026-10-21'})
            body = dict(model=model, max_tokens=max_tokens,
                        system=system + '\nReturn only JSON matching: ' + json.dumps(json_schema),
                        messages=[{'role': 'user', 'content': ([{'type': 'text', 'text': user}] + [{'type': 'image', 'source': {'type': 'base64', 'media_type': mime, 'data': data}} for mime, data in encoded]) if images else user}])
        else:
            url = 'https://generativelanguage.googleapis.com/v1beta/models/' + quote(model, safe='') + ':generateContent'
            headers['x-goog-api-key'] = self._key
            body = {'systemInstruction': {'parts': [{'text': system}]},
                    'contents': [{'role': 'user', 'parts': [{'text': user}] + [{'inlineData': {'mimeType': mime, 'data': data}} for mime, data in encoded]}],
                    'generationConfig': {'maxOutputTokens': max_tokens,
                                         'responseMimeType': 'application/json', 'responseJsonSchema': json_schema}}
        thinking = os.environ.get('TT_LLM_THINKING', '').strip().lower()
        if self.provider == 'google' and thinking:
            if thinking not in ('low', 'medium', 'high'):
                raise LLMError(kind='config')
            body['generationConfig']['thinkingConfig'] = {'thinkingLevel': thinking}
        started = time.monotonic()
        finish = None
        try:
            req = request.Request(url, data=json.dumps(body).encode(), headers=headers, method='POST')
            with request.urlopen(req, timeout=timeout_s()) as response:
                payload = json.load(response)
            if self.provider == 'openai':
                choice = payload['choices'][0]
                finish = safe_enum(choice.get('finish_reason'))
                if choice['finish_reason'] != 'stop':
                    raise LLMError(kind='incomplete', finish_reason=finish)
                content = choice['message']['content']
            elif self.provider == 'anthropic':
                finish = safe_enum(payload.get('stop_reason'))
                if payload['stop_reason'] != 'end_turn':
                    raise LLMError(kind='incomplete', finish_reason=finish)
                content = ''.join(p['text'] for p in payload['content'] if p['type'] == 'text')
            else:
                candidate = payload['candidates'][0]
                finish = safe_enum(candidate.get('finishReason'))
                if candidate['finishReason'] != 'STOP':
                    raise LLMError(kind='incomplete', finish_reason=finish)
                content = ''.join(p['text'] for p in candidate['content']['parts'])
            result = json.loads(content)
            if not isinstance(result, dict):
                raise ValueError('Expected object')
            return result
        except Exception as error:
            elapsed = round(time.monotonic() - started, 3)
            if isinstance(error, LLMError):
                error.latency_s = elapsed
                raise error from None
            kind, status, provider_status = 'invalid_json', None, None
            if isinstance(error, HTTPError):
                kind, status = 'http', error.code
                try:
                    provider_status = safe_enum(json.loads(error.read(65536)).get('error', {}).get('status'))
                except Exception:
                    pass
            elif isinstance(error, (TimeoutError, socket.timeout)) or (isinstance(error, URLError) and isinstance(error.reason, TimeoutError)):
                kind = 'timeout'
            elif isinstance(error, (URLError, OSError)):
                kind = 'network'
            raise LLMError(kind=kind, http_status=status, provider_status=provider_status,
                           finish_reason=finish, latency_s=elapsed) from None


def get_llm() -> LLMClient:
    provider = os.environ.get('TT_LLM_PROVIDER', '').lower()
    model = os.environ.get('TT_LLM_MODEL', '').strip()
    variables = {'openai': 'OPENAI_API_KEY', 'anthropic': 'ANTHROPIC_API_KEY', 'google': 'GEMINI_API_KEY'}
    if provider not in variables or not model:
        raise LLMError('Set TT_LLM_PROVIDER (openai, anthropic, google) and TT_LLM_MODEL.')
    key = os.environ.get(variables[provider], '').strip()
    if not key:
        raise LLMError('Configured provider API key is missing.')
    return ProviderClient(provider, model, key)
