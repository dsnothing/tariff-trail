"""Synchronous JSON adapters. Configuration is environment-only; no request logging.

Wire formats: developers.openai.com/api/docs/guides/structured-outputs,
platform.claude.com/docs/en/api/messages/create,
ai.google.dev/gemini-api/docs/structured-output. No automatic retries or fallback.
"""
import json
import os
from typing import Protocol
from urllib import request
from urllib.parse import quote


class LLMError(RuntimeError):
    """Safe public error, without credentials or provider response bodies."""


class LLMClient(Protocol):
    def complete_json(self, *, system: str, user: str, json_schema: dict,
                      max_tokens: int = 2000) -> dict: ...


class ProviderClient:
    def __init__(self, provider, model, key):
        self.provider, self.model, self._key = provider, model, key

    def complete_json(self, *, system: str, user: str, json_schema: dict,
                      max_tokens: int = 2000) -> dict:
        headers = {'Content-Type': 'application/json'}
        if self.provider == 'openai':
            url = 'https://api.openai.com/v1/chat/completions'
            headers['Authorization'] = 'Bearer ' + self._key
            body = dict(model=self.model, max_completion_tokens=max_tokens,
                        messages=[{'role': 'system', 'content': system}, {'role': 'user', 'content': user}],
                        response_format={'type': 'json_schema', 'json_schema': {
                            'name': 'extraction', 'schema': json_schema, 'strict': False}})
        elif self.provider == 'anthropic':
            url = 'https://api.anthropic.com/v1/messages'
            headers.update({'Authorization': 'Bearer ' + self._key, 'anthropic-version': '2026-10-21'})
            body = dict(model=self.model, max_tokens=max_tokens,
                        system=system + '\nReturn only JSON matching: ' + json.dumps(json_schema),
                        messages=[{'role': 'user', 'content': user}])
        else:
            url = 'https://generativelanguage.googleapis.com/v1beta/models/' + quote(self.model, safe='') + ':generateContent'
            headers['x-goog-api-key'] = self._key
            body = {'systemInstruction': {'parts': [{'text': system}]},
                    'contents': [{'role': 'user', 'parts': [{'text': user}]}],
                    'generationConfig': {'maxOutputTokens': max_tokens,
                                         'responseMimeType': 'application/json', 'responseJsonSchema': json_schema}}
        try:
            req = request.Request(url, data=json.dumps(body).encode(), headers=headers, method='POST')
            with request.urlopen(req, timeout=30) as response:
                payload = json.load(response)
            if self.provider == 'openai':
                choice = payload['choices'][0]
                if choice['finish_reason'] != 'stop':
                    raise ValueError('Incomplete output')
                content = choice['message']['content']
            elif self.provider == 'anthropic':
                if payload['stop_reason'] != 'end_turn':
                    raise ValueError('Incomplete output')
                content = ''.join(p['text'] for p in payload['content'] if p['type'] == 'text')
            else:
                candidate = payload['candidates'][0]
                if candidate['finishReason'] != 'STOP':
                    raise ValueError('Incomplete output')
                content = ''.join(p['text'] for p in candidate['content']['parts'])
            result = json.loads(content)
            if not isinstance(result, dict):
                raise ValueError('Expected object')
            return result
        except Exception:
            # Never expose HTTP bodies, headers, URLs or chained exception messages.
            raise LLMError('LLM request failed or returned incomplete/invalid JSON.') from None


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
