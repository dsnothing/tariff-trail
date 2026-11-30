"""Deterministic scan/photo degradations for the OCR bench (numpy + Pillow only).

Every random draw comes from the caller's numpy Generator, so (seed -> bytes) is reproducible on one machine.
"""
from __future__ import annotations

import io
import math

import numpy as np
from PIL import Image, ImageFilter

MIN_EM_PX = 16.0  # ~7.7 pt @150 dpi; plan says body text no smaller than "about 8 pt at 150 dpi"

# severity weights; sum per item is capped so every in-scope item stays human-legible
_SEV = {"blur": 1.0, "noise": 1.0, "lowcontrast": 1.0, "lighting": 0.6, "skew": 0.4, "downscale": 0.6,
        "jpeg": 0.5, "perspective": 0.6, "rot": 0.1}
SEVERITY_CAP = 3.2


def plan_degradations(rng: np.random.Generator, *, kind: str, min_em_px: float, profile: str | None = None,
                      force_rot: int | None = None, force_jpeg: bool = False) -> dict:
    """Choose a degradation plan. kind: 'real' | 'spec' | 'label'. min_em_px: smallest text em height before degradation."""
    if profile is None:
        profile = str(rng.choice(["clean", "mild", "scan", "photo", "rough"], p=[0.08, 0.22, 0.34, 0.20, 0.16]))
    if kind == "label" and profile == "scan":
        profile = "photo"
    p: dict = {"profile": profile}
    P = {
        # probabilities per degradation for each profile
        "clean": dict(rot=0.25, skew=0.0, blur=0.0, noise=0.0, jpeg=0.0, lowcontrast=0.0, lighting=0.0, downscale=0.0, perspective=0.0),
        "mild": dict(rot=0.2, skew=0.35, blur=0.25, noise=0.3, jpeg=0.8, lowcontrast=0.1, lighting=0.2, downscale=0.15, perspective=0.0),
        "scan": dict(rot=0.25, skew=0.6, blur=0.3, noise=0.5, jpeg=0.85, lowcontrast=0.25, lighting=0.35, downscale=0.3, perspective=0.0),
        "photo": dict(rot=0.25, skew=0.5, blur=0.45, noise=0.45, jpeg=0.9, lowcontrast=0.25, lighting=0.7, downscale=0.25, perspective=0.9),
        "rough": dict(rot=0.25, skew=0.7, blur=0.55, noise=0.6, jpeg=1.0, lowcontrast=0.45, lighting=0.5, downscale=0.4, perspective=0.5),
    }[profile]
    if kind != "label":
        P = dict(P)
        P["perspective"] = 0.15 if profile in ("photo", "rough") else 0.0
    d = {k: bool(rng.random() < v) for k, v in P.items()}
    p["rot"] = int(rng.choice([90, 180, 270])) if d["rot"] else 0
    p["skew_deg"] = round(float(rng.uniform(1.0, 8.0) * rng.choice([-1, 1])), 2) if d["skew"] else 0.0
    p["blur_sigma"] = round(float(rng.uniform(0.6, 1.3)), 2) if d["blur"] else 0.0
    p["noise_sigma"] = round(float(rng.uniform(6, 20)), 1) if d["noise"] else 0.0
    p["jpeg_quality"] = int(rng.integers(30, 71)) if d["jpeg"] else None
    p["contrast"] = round(float(rng.uniform(0.40, 0.70)), 2) if d["lowcontrast"] else 1.0
    p["lighting"] = round(float(rng.uniform(0.18, 0.50)), 2) if d["lighting"] else 0.0
    p["shadow_band"] = bool(d["lighting"] and rng.random() < 0.4)
    p["perspective"] = round(float(rng.uniform(0.02, 0.07)), 3) if d["perspective"] else 0.0
    ds = round(float(rng.choice([0.85, 0.75, 0.65])), 2) if d["downscale"] else 1.0
    # keep every in-scope item above the 8pt@150dpi scope floor after downscale
    if min_em_px * ds < MIN_EM_PX:
        ds = 1.0 if min_em_px < MIN_EM_PX / 0.85 else ds
        while ds < 1.0 and min_em_px * ds < MIN_EM_PX:
            ds = round(ds + 0.05, 2)
    p["downscale"] = ds
    p["grayscale"] = bool(rng.random() < 0.35)
    # cap blur for small text: blur sigma must stay below ~7% of em height
    p["blur_sigma"] = round(min(p["blur_sigma"], max(0.0, 0.065 * min_em_px * ds)), 2) if p["blur_sigma"] else 0.0
    # severity cap: drop the most severe active degradations until legible
    def sev(q):
        s = 0.0
        s += _SEV["blur"] * (q["blur_sigma"] / 1.3) if q["blur_sigma"] else 0
        s += _SEV["noise"] * (q["noise_sigma"] / 20) if q["noise_sigma"] else 0
        s += _SEV["lowcontrast"] * ((1 - q["contrast"]) / 0.6) if q["contrast"] < 1 else 0
        s += _SEV["lighting"] * (q["lighting"] / 0.5) if q["lighting"] else 0
        s += _SEV["skew"] * (abs(q["skew_deg"]) / 8)
        s += _SEV["downscale"] * ((1 - q["downscale"]) / 0.35)
        s += _SEV["jpeg"] * ((70 - q["jpeg_quality"]) / 40 + 0.3) if q["jpeg_quality"] else 0
        s += _SEV["perspective"] * (q["perspective"] / 0.07) if q["perspective"] else 0
        return s
    for k in ("noise_sigma", "blur_sigma", "contrast", "lighting", "downscale", "perspective"):
        if sev(p) <= SEVERITY_CAP:
            break
        p[k] = {"contrast": 1.0, "downscale": 1.0}.get(k, 0.0)
        if k == "lighting":
            p["shadow_band"] = False
    if force_rot is not None:
        p["rot"] = int(force_rot)
    if force_jpeg and not p["jpeg_quality"]:
        p["jpeg_quality"] = int(rng.integers(45, 71))
    p["severity"] = round(sev(p), 2)
    p["flags"] = degradation_flags(p)
    return p


def degradation_flags(p: dict) -> list[str]:
    f = []
    if p["rot"]:
        f.append(f"rot{p['rot']}")
    if p["skew_deg"]:
        f.append("skew")
    if p["blur_sigma"]:
        f.append("blur")
    if p["noise_sigma"]:
        f.append("noise")
    if p["jpeg_quality"]:
        f.append("jpeg")
    if p["contrast"] < 1:
        f.append("lowcontrast")
    if p["lighting"]:
        f.append("lighting")
    if p["downscale"] < 1:
        f.append("downscale")
    if p["perspective"]:
        f.append("perspective")
    if not f:
        f.append("none")
    return f


def _lowfreq_field(rng, h, w, cells=6):
    small = rng.random((cells, cells)).astype(np.float32)
    im = Image.fromarray((small * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
    return np.asarray(im, dtype=np.float32) / 255.0


def _perspective_coeffs(src, dst):
    """Coefficients mapping output (dst) coords -> input (src) coords, for PIL Image.transform(PERSPECTIVE)."""
    A, B = [], []
    for (x, y), (u, v) in zip(dst, src):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); B.append(u)
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y]); B.append(v)
    return np.linalg.solve(np.array(A, dtype=np.float64), np.array(B, dtype=np.float64)).tolist()


def desk_background(rng, w, h) -> Image.Image:
    base = rng.choice([(176, 150, 118), (120, 120, 124), (205, 200, 190), (88, 96, 104), (150, 135, 110)])
    f = _lowfreq_field(rng, h, w, 9)[..., None]
    arr = np.array(base, dtype=np.float32)[None, None, :] * (0.78 + 0.35 * f)
    arr += rng.normal(0, 5, size=(h, w, 1)).astype(np.float32)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def apply_degradations(img: Image.Image, p: dict, rng: np.random.Generator, *, photo_canvas: bool = False) -> tuple[bytes, str, Image.Image]:
    """Return (encoded bytes, extension, final PIL image). photo_canvas: put the page on a desk-like background."""
    img = img.convert("RGB")
    bg = (255, 255, 255)
    if photo_canvas or p["perspective"]:
        pad = int(0.10 * max(img.size))
        W, H = img.width + 2 * pad, img.height + 2 * pad
        canvas = desk_background(rng, W, H)
        # soft drop shadow
        sh = Image.new("L", (W, H), 0)
        sh.paste(110, (pad + 8, pad + 10, pad + 8 + img.width, pad + 10 + img.height))
        sh = sh.filter(ImageFilter.GaussianBlur(10))
        canvas = Image.composite(Image.new("RGB", (W, H), (20, 20, 20)), canvas, sh)
        canvas.paste(img, (pad, pad))
        img = canvas
        bg = tuple(int(x) for x in np.asarray(img.resize((1, 1), Image.BOX))[0, 0])
    if p["perspective"]:
        s = p["perspective"]
        W, H = img.size
        j = lambda: float(rng.uniform(-s, s))
        # output corner -> source corner (jittered quad); photo-like keystone
        dst = [(0, 0), (W, 0), (W, H), (0, H)]
        src = [(W * max(0.0, j()) , H * max(0.0, j())), (W * (1 - max(0.0, j())), H * max(0.0, j())),
               (W * (1 - max(0.0, j())), H * (1 - max(0.0, j()))), (W * max(0.0, j()), H * (1 - max(0.0, j())))]
        img = img.transform((W, H), Image.PERSPECTIVE, _perspective_coeffs(src, dst), Image.BICUBIC, fillcolor=bg)
    if p["skew_deg"]:
        img = img.rotate(p["skew_deg"], resample=Image.BICUBIC, expand=True, fillcolor=bg)
    if p["downscale"] < 1.0:
        img = img.resize((max(1, round(img.width * p["downscale"])), max(1, round(img.height * p["downscale"]))), Image.LANCZOS)
    arr = np.asarray(img, dtype=np.float32)
    h, w = arr.shape[:2]
    if p["contrast"] < 1.0:
        c = p["contrast"]
        arr = 128 + (arr - 128) * c + (1 - c) * 40  # compress toward grey, lift blacks
    if p["lighting"]:
        a = p["lighting"]
        ang = float(rng.uniform(0, 2 * math.pi))
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        t = (xx / w - 0.5) * math.cos(ang) + (yy / h - 0.5) * math.sin(ang)
        field = 1 - a * (t + 0.5)
        if p["shadow_band"]:
            pos = float(rng.uniform(0.25, 0.75))
            band = 1 / (1 + np.exp(-(((xx / w) * math.cos(ang + 1.2) + (yy / h) * math.sin(ang + 1.2)) - pos) * 18))
            field = field * (1 - 0.5 * a * band)
        arr = arr * field[..., None]
    pil = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    if p["blur_sigma"]:
        pil = pil.filter(ImageFilter.GaussianBlur(p["blur_sigma"]))
    if p["noise_sigma"]:
        a2 = np.asarray(pil, dtype=np.float32)
        a2 = a2 + rng.normal(0, p["noise_sigma"], size=a2.shape[:2])[..., None].astype(np.float32) * (1.0 if p["grayscale"] else 1.0)
        if not p["grayscale"]:
            a2 += rng.normal(0, p["noise_sigma"] * 0.35, size=a2.shape).astype(np.float32)
        pil = Image.fromarray(np.clip(a2, 0, 255).astype(np.uint8), "RGB")
    if p["rot"]:
        pil = pil.transpose({90: Image.ROTATE_90, 180: Image.ROTATE_180, 270: Image.ROTATE_270}[p["rot"]])
    if p["grayscale"]:
        pil = pil.convert("L")
    buf = io.BytesIO()
    if p["jpeg_quality"]:
        pil.save(buf, "JPEG", quality=int(p["jpeg_quality"]), subsampling=2, optimize=False)
        return buf.getvalue(), "jpg", pil
    pil.save(buf, "PNG", compress_level=6, optimize=False)
    return buf.getvalue(), "png", pil
