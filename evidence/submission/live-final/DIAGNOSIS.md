# Official API reference inspection — 2026-12-01

Sources inspected before changing the adapter:
- https://aistudio.google.com/api-reference/generate-content — documents POST /v1beta/models/{model}:generateContent, responseMimeType and responseJsonSchema. Existing adapter uses that endpoint and those configuration fields.
- https://aistudio.google.com/docs/structured-output — JSON Schema/Pydantic output is supported; nested anyOf unions are documented. Complex schemas can be rejected; that possibility must be distinguished from service unavailability using actual response evidence.
- https://aistudio.google.com/docs/models/gemini-3.8-flash — exact model code gemini-3.8-flash, text inputs, JSON structured output, and low/medium/high thinking supported. Minimal thinking is unsupported. The live runner defaults to no explicit thinking setting.
- https://aistudio.google.com/docs/models/gemini-3.5-flash — deprecated; requests automatically routed to gemini-3.6-flash. A request naming 3.5 does not prove native 3.5 inference.
- https://aistudio.google.com/docs/api-errors — 400 invalid argument and 503 service unavailable have different meanings. It describes 503 as overload/down, but does not establish the root cause for a particular request or prove the full extraction schema valid.

Plan: first minimal text-only generation without system instructions, JSON schema, or thinking configuration; then a tiny schema request, then fresh supplier extraction through unmodified extractor/pipeline. Each phase is explicitly launched once, with a six-call persisted cap and a 58-second worker deadline. No automatic provider retries or fallback.

Interpretation limits: if plain and structured requests both fail with 503, availability is blocked independently of the extraction schema. This does not establish that a full extraction request would otherwise pass, nor measure model accuracy. If a schema request returns 400, preserve its sanitized actual message and investigate that concrete error before changing production code.
