# Wave 10 — Local OCR (locked plan, Overseer Claude Opus 5.5, 2026-11-30)

## Goal
OCR of printed English supplier/product spec scans and label images must produce usable, correct text
at least 95% of the time on a measured, frozen, independent evaluation set. It must work with the network
blocked, with no API key, and when the cloud provider returns 503.

## Host evidence (Overseer probe, 2026-11-30)
- `Windows.Media.Ocr.OcrEngine` works on this host (Windows 11 Home 10.0.26200).
  Installed recognizer languages: en-GB, en-US, fr-CA, zh-Hans-CN. `MaxImageDimension` = 10000.
- Callable from plain desktop Python with no package identity through the PyPI `winrt` projection packages
  (tested in a scratch venv): `winrt-runtime 4.2.1`, `winrt-Windows.Media.Ocr`, `winrt-Windows.Graphics.Imaging`,
  `winrt-Windows.Storage.Streams`, `winrt-Windows.Foundation`, `winrt-Windows.Foundation.Collections`,
  `winrt-Windows.Globalization` (all `4!10.0.28000.2957`). `SoftwareBitmap.create_copy_from_buffer` (BGRA8) and
  `OcrEngine.try_create_from_language(Language("en-US"))` then `recognize_async` worked.
- Snipping Tool "Text actions" is a GUI feature, not an API. It is not used.
- No Tesseract on the host.

## Scope (locked before coding and benchmarking)
In scope (main metric): common English printed supplier/product spec sheets and label images; scanned PDFs within the
existing 5 OCR page limit; realistic rotation (including 90/180/270 and small skew up to about ±8°), blur, noise, JPEG
artefacts, low contrast, small text (body text no smaller than about 8 pt at 150 dpi equivalent), tables and multiple columns.
Out of scope (reported separately, never mixed into the main denominator): handwriting, deliberately illegible inputs,
non-English or mixed-language text. Expected behaviour there: a truthful rejection or limitation, never invented text.

## Metric (document-level, locked)
One item = one page image or one label image. An item PASSES only if all hold on the actual engine output:
1. Word accuracy: order-insensitive bag-of-words F1 >= 0.95 after normalisation (Unicode NFKC, lowercase,
   strip punctuation at word edges; keep `%`, `.` and `,` inside numbers).
2. Critical tokens: every critical token in the truth appears exactly (as a whole token) in the output. Critical tokens are
   numbers (including decimals and percentages such as `65%`, `4.5`, `180`), codes such as HS/style numbers (`6110.20`, `ST-4471`),
   units attached to numbers (`gsm`, `g/m2`, `cm`, `kg`), and fibre names (cotton, polyester, elastane, spandex, nylon, polyamide,
   wool, viscose, rayon, acrylic, linen, silk, modal, lyocell, cashmere).
3. Not rejected. A truthful "unreadable" rejection of an in-scope item counts as a FAILURE in the usable-OCR metric.
Secondary (reported, not part of pass/fail): order-sensitive CER, critical-token recall overall.
Availability (separate): share of calls that returned without engine error. Latency: p50/p95 seconds per item.
Report: n, passes, rate, Wilson 95% interval, breakdown by source (real-document-derived vs synthetic) and by degradation.
Claim 95% only for this measured scope.

## Evaluation design
- Evaluator (independent, Claude Sonnet) owns `eval/ocr_bench/**`. Builder (Codex) owns `eval/ocr_dev/**`. Neither reads the other's
  data, generators or seeds. The builder never tunes against `eval/ocr_bench`.
- Frozen set: >=120 in-scope items, no repeated identical content; each source page used once. At least 40% derived from real,
  public, appropriately licensed documents (for example US government public-domain PDFs with clean text layers: truth taken from the
  text layer, then spot-checked visually, rendered and degraded). The rest independently rendered synthetic spec sheets/labels with known
  truth. Plus >=20 out-of-scope items. Disclose the synthetic share and that "real" means real documents rendered and degraded, not
  physical camera scans.
- Freeze: `eval/ocr_bench/MANIFEST.json` lists every item with sha256, source URL, licence, degradation and truth sha256, and is
  committed by the Overseer BEFORE any scoring run.
- If the rate is below 95%: the builder improves on `eval/ocr_dev` only, then the evaluator builds a fresh validation set and the
  engine is re-scored on it. Old-set results are still reported.

## Locked interface (builder implements, evaluator calls)
```python
# engine/ingest/ocr.py
class OcrUnavailable(Exception):
    reason: str   # 'unsupported_os' | 'missing_package' | 'missing_language' | 'engine_error' | 'timeout' | 'too_large'
    # str(exc) is a short, user-safe message.

@dataclass(frozen=True)
class OcrResult:
    text: str            # lines joined by '\n'
    status: str          # 'ok' | 'unreadable'   (unreadable => text may be '' and must not be used as evidence)
    engine: str          # 'windows.media.ocr'
    engine_version: str  # e.g. Windows build + winrt package version
    language: str        # BCP-47 tag actually used, e.g. 'en-US'
    local: bool          # True
    seconds: float
    rotation: int        # 0/90/180/270 applied by the engine wrapper
    notes: tuple[str, ...] = ()

def ocr_image(data: bytes, *, language: str = 'en-US', timeout_s: float = 30.0) -> OcrResult: ...
    # data = PNG/JPEG/WEBP bytes. Raises OcrUnavailable. Never calls the network.
def status() -> dict: ...   # {'ok': bool, 'engine': str, 'engine_version': str|None, 'languages': [str], 'reason': str|None}
```
Engine selection: env `TT_OCR_ENGINE` = `local` (default) | `provider` (previous Gemini/OpenAI/Anthropic page transcription) | `off`.
With `local`, a missing Windows OCR language or non-Windows OS gives a clear limitation/error naming the fix. No hidden cloud fallback.

## Contract additions (additive; old stored cases must still load)
- `Derivation.method` adds `'local_ocr'`. New optional fields: `engine`, `engine_version`, `language`, `local: bool | None`.
- `TextSegment` adds optional `derived_by: Literal['local_ocr','provider_ocr','provider_vision'] | None`.
- Photo uploads: local OCR fills `visible_text` segments (`derived_by='local_ocr'`). Provider vision still produces `observation`
  segments when available; if vision fails or is not configured, the document still succeeds with local text plus a limitation saying
  visual observations were unavailable. Machine-read caps (0.75) and the instruction detector apply to all OCR text unchanged.

## File ownership (shared checkout, no git writes by workers)
- Codex builder: `engine/ingest/ocr.py` (new), `engine/ingest/pdf.py`, `engine/ingest/photo.py`, `engine/ingest/document.py` (only if
  needed), `contracts/models.py` (only the additions above), `requirements.txt`, `README.md` (OCR/setup section), `tests/test_ocr10*.py`,
  `eval/ocr_dev/**`, `web/src/components/SourceDocumentViewer.tsx` (only small truthful label/badge text), regenerated
  `web/src/types/generated/*`, `handoffs/CODEX-10.md`.
- Sonnet evaluator: `eval/ocr_bench/**`, `handoffs/EVAL-OCR-10.md`.
- Overseer: `HANDOFF.md`, this file, commits.
