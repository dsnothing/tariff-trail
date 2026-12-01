"""Bounded, in-memory Windows OCR. No provider or network dependencies.

Preserve Windows' line order and its text within each line verbatim.
Preprocessing changes pixels only, never the recognized characters.
"""
from dataclasses import dataclass
from importlib.metadata import version, PackageNotFoundError
from io import BytesIO
import math
import queue
import re
import sys
import threading
import time

from PIL import Image, ImageFilter, ImageOps, ImageStat

ENGINE = 'windows.media.ocr'
MAX_PIXELS = 32_000_000
# A timed-out native call may take a little longer to cancel. Bound outstanding work.
_slots = threading.BoundedSemaphore(2)
_state_lock = threading.Lock()
_workers = {}
_native_orphans = {}
_MAX_ORPHANS = 3
_CANCEL_GRACE_S = 5.0
_FIX_LANGUAGE = ('Install the English OCR language in Settings > Time & language > Language, '
                 'or run Add-WindowsCapability -Online -Name Language.OCR~~~en-US~0.0.1.0 as administrator.')
_MESSAGES = {
    'unsupported_os': 'Local Windows OCR requires Windows 10 or 11. Use a Windows computer, or explicitly select TT_OCR_ENGINE=provider.',
    'missing_package': 'Windows OCR packages are missing. Run python -m pip install -r requirements.txt.',
    'missing_language': 'The requested Windows OCR language is unavailable. ' + _FIX_LANGUAGE,
    'engine_error': 'Windows OCR could not read this image. Try a clear PNG or JPEG scan.',
    'timeout': 'Windows OCR timed out. Try a smaller or clearer image.',
    'too_large': 'Image exceeds the local OCR limit of 32 million decoded pixels.',
}


class OcrUnavailable(Exception):
    reason: str

    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(_MESSAGES[reason])


@dataclass(frozen=True)
class OcrResult:
    text: str
    status: str
    engine: str
    engine_version: str
    language: str
    local: bool
    seconds: float
    rotation: int
    notes: tuple[str, ...] = ()


def _api():
    if sys.platform != 'win32':
        raise OcrUnavailable('unsupported_os')
    try:
        import winrt.windows.foundation
        import winrt.windows.foundation.collections
        from winrt.windows.media.ocr import OcrEngine
        from winrt.windows.globalization import Language
        from winrt.windows.graphics.imaging import SoftwareBitmap, BitmapPixelFormat
        from winrt.windows.storage.streams import DataWriter
        return OcrEngine, Language, SoftwareBitmap, BitmapPixelFormat, DataWriter
    except (ImportError, OSError):
        raise OcrUnavailable('missing_package') from None


def _version():
    try:
        build = sys.getwindowsversion()
        return f'Windows {build.major}.{build.minor}.{build.build}; winrt-runtime {version("winrt-runtime")}; OCR {version("winrt-Windows.Media.Ocr")}'
    except PackageNotFoundError:
        raise OcrUnavailable('missing_package') from None


def _language(OcrEngine, Language, requested):
    if OcrEngine.is_language_supported(Language(requested)):
        return requested
    if requested.lower().startswith('en-'):
        for installed in OcrEngine.available_recognizer_languages:
            if installed.language_tag.lower().startswith('en-'):
                return installed.language_tag
    raise OcrUnavailable('missing_language')


def status() -> dict:
    result = dict(ok=False, engine=ENGINE, engine_version=None, languages=[], reason=None)
    try:
        OcrEngine, Language, *_ = _api()
        result['engine_version'] = _version()
        result['languages'] = [v.language_tag for v in OcrEngine.available_recognizer_languages]
        _language(OcrEngine, Language, 'en-US')
        result['ok'] = True
    except OcrUnavailable as exc:
        result['reason'] = exc.reason
    except Exception:
        result['reason'] = 'engine_error'
    return result


# Used only to rank orientation/preprocessing candidates, never to correct output.
_COMMON = set('the a an and or for with of to in is from by on at as this not no all '
              'product specification material composition weight size style model number '
              'cotton polyester nylon elastane spandex polyamide wool viscose rayon acrylic '
              'linen silk modal lyocell cashmere fabric knit woven shirt made care wash '
              'country origin supplier label length width height colour color description '
              'contents instructions use do machine dry item code test value total cm gsm kg'.split())


def _quality(text):
    words = re.findall(r"[A-Za-z]+", text.lower())
    if not words:
        return 0.0
    good = sum(len(w) >= 2 and (any(c in 'aeiouy' for c in w)) for w in words)
    common = sum(w in _COMMON for w in words)
    singles = sum(len(w) == 1 and w not in ('a', 'i') for w in words)
    # Reward recovered content but penalize sideways single-letter noise.
    structure = len(re.findall(r'\b\d+(?:\.\d+)?%|\b[A-Za-z]{1,8}-\d+\b', text))
    return max(0., (good + 3 * common - singles) / max(1, len(words))) * math.log2(2 + good) + .2 * structure


def _usable(text):
    words = re.findall(r'[A-Za-z]{2,}', text)
    if len(words) == 1 and words[0].lower() in _COMMON and re.search(r'\d', text):
        return True  # A short composition label such as "100% cotton" is useful.
    return len(words) >= 2 and sum(len(w) for w in words) >= 6 and _quality(text) >= 1.0


def _prepare(data, max_dimension):
    try:
        with Image.open(BytesIO(data)) as original:
            if original.width * original.height > MAX_PIXELS:
                raise OcrUnavailable('too_large')
            image = ImageOps.exif_transpose(original).convert('RGBA')
            background = Image.new('RGBA', image.size, 'white')
            background.alpha_composite(image)
            image = ImageOps.grayscale(background)
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise OcrUnavailable('too_large') from None
    except OcrUnavailable:
        raise
    except Exception:
        raise OcrUnavailable('engine_error') from None
    # Preserve faint glyph edges; do not binarize or sharpen away decimal points.
    image = ImageOps.autocontrast(image)
    limit = min(max_dimension, 6000)
    scale = min(2.0 if max(image.size) < 3000 else 1.0,
                limit / max(image.size), math.sqrt(MAX_PIXELS / (image.width * image.height)))
    if scale != 1:
        image = image.resize((max(1, round(image.width * scale)), max(1, round(image.height * scale))), Image.Resampling.LANCZOS)
    return image


def _recognize(data, language, deadline):
    OcrEngine, Language, SoftwareBitmap, PixelFormat, DataWriter = _api()
    engine = OcrEngine.try_create_from_language(Language(_language(OcrEngine, Language, language)))
    if engine is None:
        raise OcrUnavailable('missing_language')
    image = _prepare(data, OcrEngine.max_image_dimension)
    if ImageStat.Stat(image).stddev[0] < .5:
        return '', 0, engine.recognizer_language.language_tag, ('No readable printed text.',)

    def read(pixels):
        if time.monotonic() >= deadline:
            raise OcrUnavailable('timeout')
        scale = min(1., OcrEngine.max_image_dimension / max(pixels.size),
                    math.sqrt(MAX_PIXELS / (pixels.width * pixels.height)))
        if scale < 1:
            pixels = pixels.resize((max(1, int(pixels.width * scale)), max(1, int(pixels.height * scale))), Image.Resampling.LANCZOS)
        writer = DataWriter()
        bitmap = None
        retained = False
        try:
            writer.write_bytes(pixels.convert('RGBA').tobytes('raw', 'BGRA'))
            bitmap = SoftwareBitmap.create_copy_from_buffer(writer.detach_buffer(), PixelFormat.BGRA8, pixels.width, pixels.height)
            # Use native completion callbacks instead of an asyncio event loop:
            # Windows asyncio builds its wake-up socketpair over TCP loopback.
            # OCR itself needs no sockets at all.
            done = threading.Event()
            if time.monotonic() >= deadline:
                raise OcrUnavailable('timeout')
            operation = engine.recognize_async(bitmap)
            key = object()
            def completed(*_):
                with _state_lock:
                    done.set()
                    resources = _native_orphans.pop(key, None)
                if resources is not None:
                    try:
                        resources[1].close()
                    finally:
                        resources[2].close()
            operation.completed = completed
            if not done.wait(max(0., deadline - time.monotonic())):
                try:
                    operation.cancel()
                finally:
                    if not done.wait(_CANCEL_GRACE_S):
                        # Retain native buffers until completion, without pinning slots.
                        with _state_lock:
                            if not done.is_set():
                                _native_orphans[key] = (operation, bitmap, writer)
                                retained = True
                raise OcrUnavailable('timeout')
            result = operation.get_results()
            text = '\n'.join(line.text for line in result.lines)
            angle = result.text_angle
            return text, angle.value if hasattr(angle, 'value') else angle
        finally:
            if not retained:
                if bitmap is not None:
                    bitmap.close()
                writer.close()

    best = ('', 0, 0., None, image)
    for rotation in (0, 90, 180, 270):
        pixels = image if rotation == 0 else image.rotate(rotation, expand=True)
        text, angle = read(pixels)
        score = _quality(text)
        if score > best[2]:
            best = (text, rotation, score, angle, pixels)
        # A high quality upright read needs no quarter-turn search.
        if rotation == 0 and score >= 9:
            break
    text, rotation, score, angle, pixels = best
    notes = []
    if angle is not None:
        angle = (angle + 180) % 360 - 180
    if angle is not None and .3 < abs(angle) <= 12:
        # Windows text_angle is clockwise; Pillow's positive rotation is counterclockwise.
        deskew_pixels = pixels.rotate(angle, expand=True, fillcolor=255, resample=Image.Resampling.BICUBIC)
        deskewed, _ = read(deskew_pixels)
        if _quality(deskewed) >= score:
            text = deskewed
            score = _quality(text)
            pixels = deskew_pixels
            notes.append(f'Deskewed {angle:.2f} degrees.')
    # A second pixel-only pass helps wide/monospaced glyphs and faint punctuation.
    # Keep one complete native read; never merge candidates or repair characters.
    narrow = pixels.resize((max(1, round(pixels.width * .75)), pixels.height), Image.Resampling.LANCZOS)
    narrow = narrow.filter(ImageFilter.UnsharpMask(radius=1, percent=180, threshold=3))
    alternative, _ = read(narrow)
    if _quality(alternative) > score:
        text = alternative
        notes.append('Selected a sharpened, narrower glyph pass.')
    if not _usable(text):
        text = ''
        notes.append('No usable printed text; verify the original.')
    return text, rotation, engine.recognizer_language.language_tag, tuple(notes)


def ocr_image(data: bytes, *, language: str = 'en-US', timeout_s: float = 30.0) -> OcrResult:
    start = time.monotonic()
    if not math.isfinite(timeout_s) or timeout_s <= 0:
        raise OcrUnavailable('timeout')
    _api()  # Fail clearly before launching a worker on unsupported hosts.
    engine_version = _version()
    with _state_lock:
        if sum(_workers.values()) + len(_native_orphans) >= _MAX_ORPHANS:
            raise OcrUnavailable('engine_error')
    if not _slots.acquire(timeout=timeout_s):
        raise OcrUnavailable('timeout')
    remaining = timeout_s - (time.monotonic() - start)
    if remaining <= 0:
        _slots.release()
        raise OcrUnavailable('timeout')
    output = queue.Queue(maxsize=1)
    token = object()
    with _state_lock:
        if sum(_workers.values()) + len(_native_orphans) >= _MAX_ORPHANS:
            _slots.release()
            raise OcrUnavailable('engine_error')
        _workers[token] = False

    def worker():
        try:
            value = _recognize(data, language, start + timeout_s)
            output.put(value)
        except BaseException as exc:
            output.put(exc)
        finally:
            with _state_lock:
                _workers.pop(token, None)

    try:
        try:
            threading.Thread(target=worker, name='windows-ocr', daemon=True).start()
        except RuntimeError:
            with _state_lock:
                _workers.pop(token, None)
            raise OcrUnavailable('engine_error') from None
        result = output.get(timeout=remaining)
    except queue.Empty:
        with _state_lock:
            if token in _workers:
                _workers[token] = True
        raise OcrUnavailable('timeout') from None
    finally:
        _slots.release()
    if isinstance(result, OcrUnavailable):
        raise result
    if isinstance(result, TimeoutError):
        raise OcrUnavailable('timeout') from None
    if isinstance(result, BaseException):
        raise OcrUnavailable('engine_error') from None
    text, rotation, actual_language, notes = result
    return OcrResult(text, 'ok' if text else 'unreadable', ENGINE, engine_version, actual_language,
                     True, time.monotonic() - start, rotation, notes)
