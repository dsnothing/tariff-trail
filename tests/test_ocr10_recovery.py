"""Regression coverage for native cancellation, isolation, and document budgets."""
from io import BytesIO
from types import SimpleNamespace
import threading
import time

import pytest
from pypdf import PdfWriter

from engine.ingest import ocr, photo, pdf


def test_blocked_workers_release_slots_and_recover(monkeypatch):
    gate = threading.Event()
    finished = threading.Event()
    monkeypatch.setattr(ocr, '_api', lambda: ())
    monkeypatch.setattr(ocr, '_version', lambda: 'test-version')
    def stuck(*args):
        gate.wait()
        finished.set()
        return 'Printed text 4.5', 0, 'en-US', ()
    monkeypatch.setattr(ocr, '_recognize', stuck)
    try:
        for _ in range(2):
            with pytest.raises(ocr.OcrUnavailable, match='timed out'):
                ocr.ocr_image(b'', timeout_s=.03)
        monkeypatch.setattr(ocr, '_recognize', lambda *args: ('Printed text 4.5', 0, 'en-US', ()))
        assert ocr.ocr_image(b'', timeout_s=.5).text == 'Printed text 4.5'
    finally:
        gate.set()
        assert finished.wait(1)


def test_orphans_fail_fast_then_recover(monkeypatch):
    gate = threading.Event()
    monkeypatch.setattr(ocr, '_api', lambda: ())
    monkeypatch.setattr(ocr, '_version', lambda: 'test-version')
    monkeypatch.setattr(ocr, '_recognize', lambda *args: (gate.wait(), 0, 'en-US', ()))
    # Use private bookkeeping to avoid interactions with an earlier timed-out worker.
    monkeypatch.setattr(ocr, '_workers', {})
    try:
        for _ in range(3):
            with pytest.raises(ocr.OcrUnavailable) as exc:
                ocr.ocr_image(b'', timeout_s=.02)
            assert exc.value.reason == 'timeout'
        start = time.monotonic()
        with pytest.raises(ocr.OcrUnavailable) as exc:
            ocr.ocr_image(b'', timeout_s=10)
        assert exc.value.reason == 'engine_error' and time.monotonic() - start < .2
    finally:
        gate.set()
        deadline = time.monotonic() + 1
        while ocr._workers and time.monotonic() < deadline:
            time.sleep(.005)
        assert not ocr._workers


def test_local_photo_never_uses_provider_printed_text(monkeypatch):
    monkeypatch.setenv('TT_OCR_ENGINE', 'local')
    def unavailable(*args):
        raise ocr.OcrUnavailable('missing_language')
    monkeypatch.setattr(photo, 'ocr_image', unavailable)
    monkeypatch.setattr(photo, 'vision', lambda *args: (
        dict(observations=['A folded shirt.'], visible_text=['CLOUD PRINTED 6110.20']), SimpleNamespace()))
    result = photo.extract(b'pixels', 'image/png')
    assert 'A folded shirt.' in result['text']
    assert 'CLOUD PRINTED' not in result['text']
    assert not any(s['kind'] == 'visible_text' for s in result['segments'])
    assert any('language' in note for note in result['limitations'])


def test_english_gb_only_host():
    class EnglishGB:
        available_recognizer_languages = [SimpleNamespace(language_tag='en-GB')]
        @staticmethod
        def is_language_supported(tag):
            return tag == 'en-GB'
    assert ocr._language(EnglishGB, str, 'en-US') == 'en-GB'
    with pytest.raises(ocr.OcrUnavailable):
        ocr._language(EnglishGB, str, 'fr-FR')


def test_missing_version_is_safe(monkeypatch):
    def missing(*args):
        raise ocr.PackageNotFoundError()
    monkeypatch.setattr(ocr, 'version', missing)
    monkeypatch.setattr(ocr, '_api', lambda: ())
    with pytest.raises(ocr.OcrUnavailable) as exc:
        ocr.ocr_image(b'')
    assert exc.value.reason == 'missing_package'


def test_native_cancel_wait_is_bounded_and_keeps_buffers(monkeypatch):
    from PIL import Image
    closed = []
    class Buffer:
        def write_bytes(self, data): pass
        def detach_buffer(self): return b'buffer'
        def close(self): closed.append(self)
    bitmap = Buffer()
    operation = SimpleNamespace(completed=None, cancel=lambda: None)
    engine = SimpleNamespace(recognizer_language=SimpleNamespace(language_tag='en-US'),
                             recognize_async=lambda _: operation)
    api = SimpleNamespace(max_image_dimension=10000, is_language_supported=lambda _: True,
                          try_create_from_language=lambda _: engine)
    monkeypatch.setattr(ocr, '_api', lambda: (api, str,
        SimpleNamespace(create_copy_from_buffer=lambda *args: bitmap), SimpleNamespace(BGRA8=0), Buffer))
    monkeypatch.setattr(ocr, '_prepare', lambda *args: Image.effect_noise((30, 30), 50))
    monkeypatch.setattr(ocr, '_CANCEL_GRACE_S', .03)
    monkeypatch.setattr(ocr, '_native_orphans', {})
    start = time.monotonic()
    with pytest.raises(ocr.OcrUnavailable) as exc:
        ocr._recognize(b'pixels', 'en-US', start + .02)
    assert exc.value.reason == 'timeout' and time.monotonic() - start < .5
    assert len(ocr._native_orphans) == 1 and not closed
    operation.completed()
    assert not ocr._native_orphans and len(closed) == 2


def test_exact_cer_distance():
    from eval.ocr_dev.score import edit_distance
    assert edit_distance('kitten', 'sitting') == 3
    assert edit_distance('', 'printed') == 7
    assert edit_distance('6110.20 4.5 65%', '611020 45 65') == 3


def test_pdf_document_budget_reports_unread_pages(monkeypatch):
    monkeypatch.setenv('TT_OCR_ENGINE', 'local')
    clock = [100.]
    monkeypatch.setattr(pdf, 'time', SimpleNamespace(monotonic=lambda: clock[0]))
    monkeypatch.setattr(pdf, '_render', lambda *args: b'pixels')
    calls = []
    def read(data, *, timeout_s):
        calls.append(timeout_s)
        clock[0] += 46
        return ocr.OcrResult('Printed supplier text.', 'ok', ocr.ENGINE, 'test', 'en-US', True, 0, 0)
    monkeypatch.setattr(pdf, 'ocr_image', read)
    writer = PdfWriter()
    for _ in range(4): writer.add_blank_page(width=300, height=200)
    out = BytesIO(); writer.write(out)
    result = pdf.extract(out.getvalue())
    assert calls == [30., 30.]
    assert all(any(f'Page {n}' in note and 'time limit' in note for note in result['limitations']) for n in (3, 4))


def test_pdf_passes_remaining_budget(monkeypatch):
    monkeypatch.setenv('TT_OCR_ENGINE', 'local')
    clock = [100.]
    monkeypatch.setattr(pdf, 'time', SimpleNamespace(monotonic=lambda: clock[0]))
    monkeypatch.setattr(pdf, '_render', lambda *args: b'pixels')
    calls = []
    def read(data, *, timeout_s):
        calls.append(timeout_s); clock[0] += 28
        return ocr.OcrResult('Printed supplier text.', 'ok', ocr.ENGINE, 'test', 'en-US', True, 0, 0)
    monkeypatch.setattr(pdf, 'ocr_image', read)
    writer = PdfWriter()
    for _ in range(4): writer.add_blank_page(width=300, height=200)
    out = BytesIO(); writer.write(out)
    pdf.extract(out.getvalue())
    assert calls == [30., 30., 30., 6.]
