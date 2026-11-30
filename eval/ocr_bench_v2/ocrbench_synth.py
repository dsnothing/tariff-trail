"""OCR bench v2 synthetic generators: v1 layouts (code unchanged) + NEW fonts, extra vocabulary and 4 NEW layout families
(landscape packing list, lab test report, dense three-column catalogue, shipping label).

Original v1 docstring: independent synthetic supplier spec sheets, garment/product labels and out-of-scope inputs (known truth).

All sizes are authored at 150 dpi px and multiplied by a per-item scale; truth is the exact text drawn, in draw order.
"""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FD = "C:/Windows/Fonts/"
FAMILIES = {  # name: (regular, bold)
    "arial": ("arial.ttf", "arialbd.ttf"), "calibri": ("calibri.ttf", "calibrib.ttf"),
    "times": ("times.ttf", "timesbd.ttf"), "verdana": ("verdana.ttf", "verdanab.ttf"),
    "tahoma": ("tahoma.ttf", "tahomabd.ttf"), "segoeui": ("segoeui.ttf", "segoeuib.ttf"),
    "georgia": ("georgia.ttf", "georgiab.ttf"), "trebuchet": ("trebuc.ttf", "trebucbd.ttf"),
    "cambria": ("cambria.ttc", "cambriab.ttf"), "corbel": ("corbel.ttf", "corbelb.ttf"),
    "candara": ("Candara.ttf", "Candarab.ttf"), "courier": ("cour.ttf", "courbd.ttf"),
    # --- v2 additions (families v1 never used) ---
    "arialnarrow": ("arialn.ttf", "arialnb.ttf"), "lucidasans": ("lsans.ttf", "lsansd.ttf"), "bookman": ("bookos.ttf", "bookosb.ttf"),
    "palatino": ("pala.ttf", "palab.ttf"), "constantia": ("constan.ttf", "constanb.ttf"), "rockwell": ("rock.ttf", "rockb.ttf"),
    "consolas": ("consola.ttf", "consolab.ttf"),
}
SANS = ["arial", "calibri", "verdana", "tahoma", "segoeui", "trebuchet", "corbel", "candara", "arialnarrow", "lucidasans"]
SERIF = ["times", "georgia", "cambria", "bookman", "palatino", "constantia"]


@lru_cache(maxsize=512)
def _font(path: str, px: int):
    return ImageFont.truetype(FD + path, px)


def fnt(family: str, px: int, bold=False):
    reg, bd = FAMILIES[family]
    return _font(bd if bold else reg, int(px))


def pick(rng, seq):
    return seq[int(rng.integers(len(seq)))]


# ---- content vocab ----------------------------------------------------------
PREFIX = ["Nova", "Harbor", "Pinnacle", "Lotus", "Sunrise", "Evergreen", "Orient", "Golden Star", "Silverline", "Blue Ridge",
          "Meridian", "Crescent", "Atlas", "Jade Palm", "Northgate", "Redwood", "Summit", "Bayview", "Aurora", "Ironwood",
          "Lakeside", "Cedar", "Oriole", "Sapphire", "Windmill", "Falcon", "Riverstone", "Maple Leaf", "Coral", "Zenith"]
SUFFIX = ["Textiles Co., Ltd.", "Garments Ltd.", "Apparel Manufacturing", "Knitwear Co.", "Mills Pvt. Ltd.", "Trading Co.",
          "Industries Inc.", "Fashion Group", "Fabrics Ltd.", "Clothing Factory"]
PLACES = ["Dhaka, Bangladesh", "Ho Chi Minh City, Vietnam", "Tiruppur, India", "Istanbul, Turkey", "Guangzhou, China",
          "Karachi, Pakistan", "Phnom Penh, Cambodia", "Porto, Portugal", "Lima, Peru", "Colombo, Sri Lanka",
          "Jakarta, Indonesia", "Cairo, Egypt", "Casablanca, Morocco", "Tirana, Albania"]
COUNTRIES = ["Bangladesh", "Vietnam", "India", "Turkey", "China", "Pakistan", "Cambodia", "Portugal", "Peru", "Sri Lanka", "Indonesia", "Egypt"]
PRODUCTS = [  # name, hs6 base list, knit?
    ("Crew neck T-shirt", ["6109.10", "6109.90"]), ("Hooded sweatshirt", ["6110.20", "6110.30"]),
    ("Knit cardigan", ["6110.20", "6110.30"]), ("Polo shirt", ["6105.10", "6105.20"]), ("Woven dress shirt", ["6205.20", "6205.30"]),
    ("Denim jacket", ["6201.93", "6201.92"]), ("Cargo trousers", ["6203.42", "6203.43"]), ("Stretch leggings", ["6104.62", "6104.63"]),
    ("Quilted vest", ["6202.93", "6201.93"]), ("Rain jacket", ["6201.93", "6202.93"]), ("Fleece pullover", ["6110.30", "6110.20"]),
    ("Merino sweater", ["6110.11", "6110.12"]), ("Cotton socks", ["6115.95", "6115.96"]), ("Linen blouse", ["6206.30", "6206.40"]),
    ("Pleated skirt", ["6204.53", "6204.59"]), ("Thermal base layer", ["6109.90", "6108.31"]), ("Work overall", ["6211.33", "6211.43"]),
]
FIBRE_SETS = [
    [("Cotton", 100)], [("Polyester", 100)], [("Polyester", 65), ("Cotton", 35)], [("Cotton", 95), ("Elastane", 5)],
    [("Cotton", 60), ("Polyester", 40)], [("Wool", 80), ("Nylon", 20)], [("Viscose", 70), ("Polyamide", 30)],
    [("Acrylic", 50), ("Wool", 50)], [("Linen", 55), ("Cotton", 45)], [("Modal", 60), ("Cotton", 40)],
    [("Lyocell", 100)], [("Silk", 100)], [("Cashmere", 30), ("Wool", 70)], [("Polyester", 88), ("Elastane", 12)],
    [("Nylon", 100)], [("Rayon", 65), ("Polyamide", 28), ("Spandex", 7)], [("Cotton", 78), ("Polyester", 20), ("Elastane", 2)],
    [("Polyamide", 92), ("Elastane", 8)], [("Viscose", 55), ("Linen", 45)], [("Wool", 100)],
]
COLOURS = ["Navy", "Charcoal", "Forest Green", "Burgundy", "Ecru", "Black", "Heather Grey", "Sand", "Royal Blue", "Olive", "Rust", "Slate"]
CARE = ["Machine wash cold", "Do not bleach", "Tumble dry low", "Iron on low heat", "Wash separately", "Dry clean only", "Hand wash only",
        "Do not tumble dry", "Line dry in shade", "Cool iron if needed", "Wash inside out", "Do not iron on print"]
REMARK_SENTENCES = [
    "This {p} is knitted from {fib} yarn with a fabric weight of {gsm} gsm.",
    "Minimum order quantity is {moq} pieces per colour and production lead time is {days} days after sample approval.",
    "Shrinkage after washing must not exceed {s1}% in length and {s2}% in width.",
    "Each garment is packed in a polybag, {ppc} pieces per carton, with a gross weight of {gw} kg per carton.",
    "Colour fastness to washing is grade {g1} and to rubbing is grade {g2} on the ISO grey scale.",
    "Seams are {seam} with {spi} stitches per inch and all trims must pass the buyer standard {std}.",
    "Buttons and zips are supplied by the factory and tested to {std} before shipment.",
    "The fabric width is {wd} cm and the cutting allowance is {allow} cm on all sides.",
    "Bulk production must match the approved lab dip within a tolerance of {tol} delta E.",
    "Payment terms are {pay} days from the bill of lading date and the unit price is USD {price}.",
]
PREFIX += ["Kestrel", "Brightwater", "Highland", "Tidewater", "Orchid", "Granite", "Halcyon", "Vanguard", "Pelican", "Juniper",
           "Larkspur", "Monarch", "Quarry", "Sandstone", "Topaz", "Willow Creek", "Ashford", "Beacon", "Cobalt", "Driftwood"]
SUFFIX += ["Spinning Mills", "Dyeing and Finishing Co.", "Export House", "Weaving Works", "Hosiery Co., Ltd.", "Sportswear Corp."]
PLACES += ["Surat, India", "Bursa, Turkey", "Hanoi, Vietnam", "Dongguan, China", "Faisalabad, Pakistan", "Chittagong, Bangladesh",
           "Alexandria, Egypt", "Tegucigalpa, Honduras", "Medellin, Colombia", "Bandung, Indonesia"]
COUNTRIES += ["Honduras", "Colombia", "Jordan", "Ethiopia", "Mexico"]
PRODUCTS += [("Utility shorts", ["6203.42", "6204.62"]), ("Sleep shirt", ["6208.91", "6107.21"]), ("Corduroy trousers", ["6203.42", "6204.62"]),
             ("Ribbed beanie", ["6505.00", "6505.90"]), ("Flannel shirt", ["6205.20", "6105.10"]), ("Windbreaker", ["6201.93", "6210.40"]),
             ("Compression tights", ["6104.63", "6115.29"]), ("Terry bath towel", ["6302.60", "6302.91"])]
FIBRE_SETS += [[("Cotton", 52), ("Modal", 48)], [("Polyester", 94), ("Elastane", 6)], [("Wool", 50), ("Viscose", 30), ("Polyamide", 20)],
               [("Linen", 100)], [("Cotton", 85), ("Polyester", 15)], [("Acrylic", 100)], [("Viscose", 100)], [("Nylon", 90), ("Spandex", 10)]]
COLOURS += ["Teal", "Mustard", "Plum", "Stone", "Oxford Blue", "Brick", "Pewter", "Moss"]
CARE += ["Wash with like colours", "Do not wring", "Reshape while damp", "Remove promptly from dryer", "Steam iron only"]
SEAMS = ["flatlock", "overlocked", "double needle", "bound", "taped", "lock stitched"]


def num_int(rng, lo, hi, step=1):
    return int(rng.integers(lo // step, hi // step + 1) * step)


def thousands(n: int) -> str:
    return f"{n:,}"


def composition_text(rng, fibres) -> str:
    style = int(rng.integers(0, 4))
    if style == 0:
        return " ".join(f"{p}% {n}" for n, p in fibres)
    if style == 1:
        return " / ".join(f"{p}% {n}" for n, p in fibres)
    if style == 2:
        return ", ".join(f"{p}% {n}" for n, p in fibres)
    return " ".join(f"{n} {p}%" for n, p in fibres)


def style_code(rng) -> str:
    return f"{pick(rng, ['ST', 'SK', 'JK', 'TR', 'KN', 'WV', 'MX'])}-{int(rng.integers(1000, 9999))}"


def supplier(rng) -> tuple[str, str]:
    return f"{pick(rng, PREFIX)} {pick(rng, SUFFIX)}", pick(rng, PLACES)


def hs_code(rng, product) -> str:
    base = pick(rng, product[1])
    return base if rng.random() < 0.5 else f"{base}.{num_int(rng, 10, 99)}"


def remark_paragraph(rng, product, fibres, n_sent=3) -> str:
    idx = rng.permutation(len(REMARK_SENTENCES))[:n_sent]
    out = []
    for i in idx:
        out.append(REMARK_SENTENCES[i].format(
            p=product[0].lower(), fib=pick(rng, fibres)[0].lower(), gsm=num_int(rng, 120, 420, 5), moq=thousands(num_int(rng, 300, 5000, 100)),
            days=num_int(rng, 25, 75, 5), s1=f"{rng.uniform(1.5, 5.5):.1f}", s2=f"{rng.uniform(1.5, 5.5):.1f}", ppc=num_int(rng, 12, 60, 2),
            gw=f"{rng.uniform(8, 22):.1f}", g1=f"{rng.integers(3, 5)}-{rng.integers(4, 6)}", g2=int(rng.integers(3, 5)),
            seam=pick(rng, SEAMS), spi=num_int(rng, 8, 14), std=f"EN-{int(rng.integers(100, 999))}", wd=num_int(rng, 140, 190, 5),
            allow=f"{rng.uniform(0.5, 1.5):.1f}", tol=f"{rng.uniform(0.6, 1.5):.1f}", pay=num_int(rng, 30, 90, 15), price=f"{rng.uniform(2.5, 18):.2f}"))
    return " ".join(out)


# ---- drawing canvas that records truth in draw order ------------------------
class Page:
    def __init__(self, w, h, scale, bg=(255, 255, 255), ink=(15, 15, 15)):
        self.S = scale
        self.w, self.h = round(w * scale), round(h * scale)
        self.img = Image.new("RGB", (self.w, self.h), bg)
        self.d = ImageDraw.Draw(self.img)
        self.ink = ink
        self.truth: list[str] = []
        self.min_em = 10 ** 6

    def px(self, v):
        return round(v * self.S)

    def f(self, family, size150, bold=False):
        px = self.px(size150)
        self.min_em = min(self.min_em, px)
        return fnt(family, px, bold)

    def text(self, x, y, s, font, fill=None, anchor="la", record=True):
        self.d.text((x, y), s, font=font, fill=fill or self.ink, anchor=anchor)
        if record:
            self.truth.append(s)

    def wrap(self, s, font, maxw):
        lines, cur = [], ""
        for word in s.split():
            t = (cur + " " + word).strip()
            if self.d.textlength(t, font=font) <= maxw or not cur:
                cur = t
            else:
                lines.append(cur); cur = word
        if cur:
            lines.append(cur)
        return lines

    def para(self, x, y, s, font, maxw, lead=1.35, fill=None):
        for ln in self.wrap(s, font, maxw):
            self.text(x, y, ln, font, fill)
            y += round(font.size * lead)
        return y

    def result(self):
        return self.img, "\n".join(self.truth), self.min_em


def _paper(rng):
    return pick(rng, [(255, 255, 255), (255, 255, 255), (250, 248, 240), (245, 245, 245)])


def sheet_header(pg: Page, rng, fam, title, margin):
    name, place = supplier(rng)
    f_b = pg.f(fam, 38, True)
    pg.d.rectangle([0, 0, pg.w, pg.px(120)], fill=pick(rng, [(228, 232, 238), (236, 232, 224), (222, 232, 226)]))
    pg.text(margin, pg.px(22), name, f_b)
    pg.text(margin, pg.px(74), f"{place}   Tel: +{num_int(rng, 20, 98)} {num_int(rng, 10, 99)} {num_int(rng, 1000, 9999)} {num_int(rng, 1000, 9999)}", pg.f(fam, 21))
    y = pg.px(150)
    pg.text(margin, y, title, pg.f(fam, 32, True))
    ref = f"Ref: TS-{int(rng.integers(2024, 2027))}-{int(rng.integers(100, 999)):04d}   Rev {int(rng.integers(1, 9)):02d}   Issued {int(rng.integers(2025, 2027))}-{int(rng.integers(1, 13)):02d}-{int(rng.integers(1, 29)):02d}"
    pg.text(margin, y + pg.px(48), ref, pg.f(fam, 21))
    return y + pg.px(100)


def make_spec_table(rng):
    fam = pick(rng, SANS + SERIF[:2])
    S = float(pick(rng, [1.0, 1.0, 1.33]))
    A4 = rng.random() < 0.6
    pg = Page(1240, 1754, S, _paper(rng)) if A4 else Page(1275, 1650, S, _paper(rng))
    prod = pick(rng, PRODUCTS)
    fibres = pick(rng, FIBRE_SETS)
    M = pg.px(70)
    y = sheet_header(pg, rng, fam, "TECHNICAL SPECIFICATION SHEET", M)
    gsm = num_int(rng, 110, 450, 5)
    rows = [
        ("Style No.", style_code(rng)), ("Description", prod[0]), ("Colour", pick(rng, COLOURS)),
        ("Fabric composition", composition_text(rng, fibres)),
        ("Fabric weight", f"{gsm} gsm" if rng.random() < 0.6 else f"{gsm} g/m2"),
        ("Fabric width", f"{num_int(rng, 140, 190, 5)} cm"), ("HS code", hs_code(rng, prod)),
        ("Country of origin", pick(rng, COUNTRIES)), ("MOQ", f"{thousands(num_int(rng, 300, 6000, 100))} pcs"),
        ("Unit price", f"USD {rng.uniform(2.5, 21):.2f}"), ("Lead time", f"{num_int(rng, 25, 80, 5)} days"),
        ("Carton quantity", f"{num_int(rng, 12, 72, 2)} pcs/ctn"), ("Gross weight", f"{rng.uniform(8, 24):.1f} kg"),
        ("PO number", f"PO-{int(rng.integers(2025, 2027))}-{int(rng.integers(100, 9999)):04d}"),
    ]
    order = rng.permutation(len(rows))[: int(rng.integers(10, 15))]
    rows = [rows[i] for i in sorted(order)]
    two_col = rng.random() < 0.4
    fk, fv = pg.f(fam, float(pick(rng, [21, 22, 24])), True), pg.f(fam, float(pick(rng, [22, 24, 26])))
    colw = (pg.w - 2 * M) // (2 if two_col else 1)
    rowh = pg.px(58)
    grid = pick(rng, [(120, 120, 120), (60, 60, 60), (170, 170, 170)])
    cols = [rows[: (len(rows) + 1) // 2], rows[(len(rows) + 1) // 2:]] if two_col else [rows]
    ybot = y
    for ci, col in enumerate(cols):
        x0 = M + ci * colw
        yy = y
        for k, v in col:
            pg.d.rectangle([x0, yy, x0 + colw, yy + rowh], outline=grid, width=max(1, pg.px(2)))
            pg.d.line([x0 + colw * 0.42, yy, x0 + colw * 0.42, yy + rowh], fill=grid, width=max(1, pg.px(2)))
            pg.text(x0 + pg.px(12), yy + pg.px(14), k, fk)
            pg.text(x0 + colw * 0.42 + pg.px(12), yy + pg.px(14), v, fv)
            yy += rowh
        ybot = max(ybot, yy)
    y = ybot + pg.px(40)
    pg.text(M, y, "Care instructions", pg.f(fam, 26, True)); y += pg.px(46)
    for c in rng.permutation(CARE)[: int(rng.integers(3, 6))]:
        extra = f" at {num_int(rng, 30, 60, 10)} C" if c.startswith("Machine wash") else ""
        pg.text(M + pg.px(20), y, c + extra, pg.f(fam, 23)); y += pg.px(38)
    y += pg.px(30)
    pg.text(M, y, "Remarks", pg.f(fam, 26, True)); y += pg.px(46)
    y = pg.para(M, y, remark_paragraph(rng, prod, fibres, int(rng.integers(2, 5))), pg.f(fam, 23), pg.w - 2 * M)
    small = pg.f(fam, float(pick(rng, [17, 18, 19])))
    pg.text(M, pg.h - pg.px(90), f"Confidential supplier document. Page 1 of {int(rng.integers(1, 5))}. Form QA-{int(rng.integers(10, 99))}", small)
    return (*pg.result(), dict(layout="spec_table", font=fam, scale=S, two_col=two_col))


def make_size_bom(rng):
    fam = pick(rng, SANS + SERIF[:2])
    S = float(pick(rng, [1.0, 1.0, 1.33]))
    pg = Page(1240, 1754, S, _paper(rng))
    prod = pick(rng, PRODUCTS)
    fibres = pick(rng, FIBRE_SETS)
    M = pg.px(70)
    y = sheet_header(pg, rng, fam, f"SIZE CHART AND BILL OF MATERIALS  {style_code(rng)}", M)
    sizes = pick(rng, [["XS", "S", "M", "L", "XL"], ["S", "M", "L", "XL", "XXL"], ["36", "38", "40", "42", "44"]])
    chest0 = num_int(rng, 84, 104)
    heads = ["Size", "Chest cm", "Waist cm", "Hip cm", "Length cm", "Sleeve cm"]
    cw = (pg.w - 2 * M) // len(heads)
    fh, fc = pg.f(fam, 22, True), pg.f(fam, float(pick(rng, [22, 24])))
    rh = pg.px(54)
    pg.text(M, y, "Finished garment measurements", pg.f(fam, 26, True)); y += pg.px(50)
    table = []
    for i, sz in enumerate(sizes):
        chest = chest0 + i * 5
        table.append([sz, str(chest), str(chest - num_int(rng, 4, 14)), str(chest + num_int(rng, 0, 8)), str(num_int(rng, 60, 70) + i), f"{num_int(rng, 58, 64) + i}"])
    for r in range(len(sizes) + 1):
        for c in range(len(heads)):
            x0 = M + c * cw
            if r == 0:
                pg.d.rectangle([x0, y, x0 + cw, y + rh], fill=(220, 224, 230), outline=(90, 90, 90), width=max(1, pg.px(2)))
                pg.text(x0 + pg.px(10), y + pg.px(13), heads[c], fh)
            else:
                pg.d.rectangle([x0, y, x0 + cw, y + rh], outline=(90, 90, 90), width=max(1, pg.px(2)))
                val = table[r - 1][c]
                pg.text(x0 + pg.px(10), y + pg.px(13), val, fc)
        y += rh
    y += pg.px(50)
    pg.text(M, y, "Bill of materials", pg.f(fam, 26, True)); y += pg.px(50)
    bh = ["Component", "Material", "Code", "Qty", "Unit"]
    bw = [0.22, 0.33, 0.17, 0.14, 0.14]
    comps = [("Shell fabric", composition_text(rng, fibres), f"FB-{int(rng.integers(1000, 9999))}", f"{rng.uniform(0.9, 2.6):.2f}", "m"),
             ("Rib trim", f"{pick(rng, ['Cotton', 'Polyester'])} {pick(rng, ['rib', 'jersey'])}", f"RB-{int(rng.integers(100, 999))}", f"{rng.uniform(0.1, 0.4):.2f}", "m"),
             ("Main label", "Woven polyester", f"LB-{int(rng.integers(100, 999))}", "1", "pc"),
             ("Care label", "Printed satin", f"CL-{int(rng.integers(100, 999))}", "1", "pc"),
             ("Thread", "Polyester core spun", f"TH-{int(rng.integers(100, 999))}", f"{num_int(rng, 120, 320, 10)}", "m"),
             ("Zipper", "Nylon coil", f"ZP-{int(rng.integers(100, 999))}", f"{num_int(rng, 40, 70)}", "cm"),
             ("Polybag", "LDPE 0.04 mm", f"PB-{int(rng.integers(100, 999))}", "1", "pc")]
    comps = [comps[i] for i in sorted(rng.permutation(len(comps))[: int(rng.integers(5, 8))])]
    for r in range(len(comps) + 1):
        x0 = M
        for c in range(len(bh)):
            w = int((pg.w - 2 * M) * bw[c])
            if r == 0:
                pg.d.rectangle([x0, y, x0 + w, y + rh], fill=(220, 224, 230), outline=(90, 90, 90), width=max(1, pg.px(2)))
                pg.text(x0 + pg.px(10), y + pg.px(13), bh[c], fh)
            else:
                pg.d.rectangle([x0, y, x0 + w, y + rh], outline=(90, 90, 90), width=max(1, pg.px(2)))
                pg.text(x0 + pg.px(10), y + pg.px(13), comps[r - 1][c], pg.f(fam, 21))
            x0 += w
        y += rh
    pg.text(M, pg.h - pg.px(90), f"All measurements +/- {rng.uniform(0.5, 1.5):.1f} cm. Approved {int(rng.integers(2025, 2027))}-{int(rng.integers(1, 13)):02d}-{int(rng.integers(1, 29)):02d}", pg.f(fam, 18))
    return (*pg.result(), dict(layout="size_bom", font=fam, scale=S))


def make_two_column(rng):
    fam = pick(rng, SANS + SERIF)
    S = float(pick(rng, [1.0, 1.33]))
    pg = Page(1240, 1754, S, _paper(rng))
    prod = pick(rng, PRODUCTS)
    fibres = pick(rng, FIBRE_SETS)
    M, gut = pg.px(70), pg.px(50)
    y = sheet_header(pg, rng, fam, f"PRODUCT DATASHEET {style_code(rng)}", M)
    cw = (pg.w - 2 * M - gut) // 2
    fh, fb = pg.f(fam, 26, True), pg.f(fam, float(pick(rng, [21, 22, 23])))
    # left column: description paragraphs; right column: bullet specs. Truth order: left then right.
    yl = y
    pg.text(M, yl, "Product description", fh); yl += pg.px(48)
    for _ in range(int(rng.integers(3, 5))):
        yl = pg.para(M, yl, remark_paragraph(rng, prod, fibres, 2), fb, cw) + pg.px(18)
    yr = y
    xr = M + cw + gut
    pg.text(xr, yr, "Key specifications", fh); yr += pg.px(48)
    comp = composition_text(rng, fibres)
    specs = [f"Composition: {comp}", f"Weight: {num_int(rng, 110, 450, 5)} gsm", f"HS code: {hs_code(rng, prod)}", f"Width: {num_int(rng, 140, 190, 5)} cm",
             f"Colour: {pick(rng, COLOURS)}", f"MOQ: {thousands(num_int(rng, 300, 6000, 100))} pcs", f"Origin: {pick(rng, COUNTRIES)}",
             f"Lead time: {num_int(rng, 25, 80, 5)} days", f"Net weight: {rng.uniform(0.2, 0.9):.2f} kg", f"Carton: {num_int(rng, 12, 72, 2)} pcs"]
    for s in [specs[i] for i in sorted(rng.permutation(len(specs))[: int(rng.integers(7, 11))])]:
        for j, ln in enumerate(pg.wrap(s, fb, cw - pg.px(30))):
            if j == 0:
                pg.d.ellipse([xr, yr + pg.px(10), xr + pg.px(8), yr + pg.px(18)], fill=pg.ink)  # bullet glyph (not text)
            pg.text(xr + pg.px(24), yr, ln, fb); yr += round(fb.size * 1.4)
        yr += pg.px(8)
    ye = max(yl, yr) + pg.px(30)
    pg.text(M, ye, "Care", fh); ye += pg.px(48)
    pg.text(M, ye, ", ".join(rng.permutation(CARE)[:3]), fb)
    pg.text(M, pg.h - pg.px(90), f"Specifications are subject to change. Rev {int(rng.integers(1, 9)):02d}. Page 1 of 1", pg.f(fam, float(pick(rng, [17, 18]))))
    return (*pg.result(), dict(layout="two_column", font=fam, scale=S))


def _label_bg(rng):
    return pick(rng, [(252, 252, 250), (244, 240, 228), (236, 240, 246), (250, 246, 236)])


def make_garment_label(rng):
    fam = pick(rng, SANS)
    S = float(pick(rng, [1.0, 1.33, 1.5]))
    W, H = int(rng.integers(560, 760)), int(rng.integers(820, 940))
    pg = Page(W, H, S, _label_bg(rng))
    m = pg.px(22)
    pg.d.rectangle([m, m, pg.w - m, pg.h - m], outline=(60, 60, 60), width=max(2, pg.px(3)))
    fibres = pick(rng, FIBRE_SETS)
    cx = pg.w // 2
    y = pg.px(60)
    pg.text(cx, y, f"{pick(rng, PREFIX).upper()} {pick(rng, ['WEAR', 'KNITS', 'STUDIO', 'BASICS', 'OUTDOOR'])}", pg.f(fam, 38, True), anchor="ma"); y += pg.px(84)
    pg.text(cx, y, f"Style {style_code(rng)}", pg.f(fam, 26), anchor="ma"); y += pg.px(46)
    pg.text(cx, y, f"Size {pick(rng, ['XS', 'S', 'M', 'L', 'XL', '38', '40', '42'])}", pg.f(fam, 26, True), anchor="ma"); y += pg.px(66)
    fb = pg.f(fam, float(pick(rng, [24, 26])))
    parts = [("Body", fibres)]
    if rng.random() < 0.5:
        parts.append(("Lining", pick(rng, FIBRE_SETS[:3])))
    for nm, fs in parts:
        line = f"{nm}: {composition_text(rng, fs)}" if len(parts) > 1 else composition_text(rng, fs)
        for ln in pg.wrap(line, fb, pg.w - 4 * m):
            pg.text(cx, y, ln, fb, anchor="ma"); y += round(fb.size * 1.45)
        y += pg.px(8)
    y += pg.px(16)
    pg.text(cx, y, f"Made in {pick(rng, COUNTRIES)}", pg.f(fam, 25), anchor="ma"); y += pg.px(46)
    pg.text(cx, y, f"RN {int(rng.integers(10000, 199999))}", pg.f(fam, 24), anchor="ma"); y += pg.px(60)
    for c in rng.permutation(CARE)[: int(rng.integers(3, 6))]:
        extra = f" {num_int(rng, 30, 60, 10)} C" if c.startswith("Machine wash") else ""
        for ln in pg.wrap(c + extra, pg.f(fam, 23), pg.w - 4 * m):
            pg.text(cx, y, ln, pg.f(fam, 23), anchor="ma"); y += pg.px(36)
    return (*pg.result(), dict(layout="garment_label", font=fam, scale=S))


def make_hangtag(rng):
    fam = pick(rng, SANS + SERIF[:1])
    S = float(pick(rng, [1.0, 1.33, 1.5]))
    W, H = int(rng.integers(620, 820)), int(rng.integers(700, 980))
    pg = Page(W, H, S, _label_bg(rng))
    m = pg.px(20)
    pg.d.rounded_rectangle([m, m, pg.w - m, pg.h - m], radius=pg.px(26), outline=(50, 50, 50), width=max(2, pg.px(3)))
    prod = pick(rng, PRODUCTS)
    fibres = pick(rng, FIBRE_SETS)
    x = pg.px(60)
    y = pg.px(56)
    pg.text(x, y, f"{pick(rng, PREFIX)} {pick(rng, ['Outfitters', 'Basics', 'Collective'])}", pg.f(fam, 34, True)); y += pg.px(74)
    for ln in pg.wrap(prod[0], pg.f(fam, 30, True), pg.w - 2 * x):
        pg.text(x, y, ln, pg.f(fam, 30, True)); y += pg.px(46)
    f24 = pg.f(fam, float(pick(rng, [23, 24, 25])))
    lines = [f"SKU {int(rng.integers(1000, 9999))}-{int(rng.integers(1000, 9999))}", f"Colour: {pick(rng, COLOURS)}", f"Fabric: {num_int(rng, 120, 400, 5)} gsm",
             f"Content: {composition_text(rng, fibres)}", f"Price: ${rng.uniform(12, 149):.2f}", f"Net weight: {num_int(rng, 120, 900, 10)} g",
             f"Made in {pick(rng, COUNTRIES)}"]
    y += pg.px(14)
    for s in [lines[i] for i in sorted(rng.permutation(len(lines))[: int(rng.integers(5, 8))])]:
        for ln in pg.wrap(s, f24, pg.w - 2 * x):
            pg.text(x, y, ln, f24); y += round(f24.size * 1.5)
    bx = x
    for _ in range(34):  # barcode-like bars (graphics, not text)
        bwid = int(rng.integers(1, 4)) * max(1, pg.px(2))
        pg.d.rectangle([bx, pg.h - pg.px(130), bx + bwid, pg.h - pg.px(60)], fill=(10, 10, 10)); bx += bwid + int(rng.integers(2, 5)) * max(1, pg.px(1))
        if bx > pg.w - x:
            break
    return (*pg.result(), dict(layout="hangtag", font=fam, scale=S))


def make_carton_mark(rng):
    fam = pick(rng, ["arial", "verdana", "tahoma", "courier", "calibri"])
    S = float(pick(rng, [1.0, 1.33]))
    W, H = int(rng.integers(780, 940)), int(rng.integers(620, 780))
    pg = Page(W, H, S, pick(rng, [(214, 190, 150), (222, 200, 160), (230, 214, 184)]), ink=(30, 25, 20))
    m = pg.px(26)
    pg.d.rectangle([m, m, pg.w - m, pg.h - m], outline=pg.ink, width=max(2, pg.px(4)))
    y = pg.px(52)
    x = pg.px(56)
    pg.text(x, y, f"CARTON NO. {int(rng.integers(1, 40))}/{int(rng.integers(40, 200))}", pg.f(fam, 40, True)); y += pg.px(76)
    f = pg.f(fam, float(pick(rng, [27, 28, 30])), True)
    qty = num_int(rng, 12, 72, 2)
    gw = rng.uniform(10, 26)
    lines = [f"PO NO. {int(rng.integers(4500000000, 4599999999))}", f"STYLE {style_code(rng)}", f"COLOUR {pick(rng, COLOURS).upper()}", f"QTY {qty} PCS",
             f"G.W. {gw:.1f} kg   N.W. {gw - rng.uniform(0.8, 2.2):.1f} kg", f"MEAS. {num_int(rng, 40, 70)} x {num_int(rng, 30, 50)} x {num_int(rng, 25, 45)} cm"]
    for s in lines:
        pg.text(x, y, s, f); y += round(f.size * 1.55)
    pg.text(x, y + pg.px(10), f"MADE IN {pick(rng, COUNTRIES).upper()}", pg.f(fam, 34, True))
    return (*pg.result(), dict(layout="carton_mark", font=fam, scale=S))



# ======================= v2 NEW LAYOUT FAMILIES ===================================================
STREETS = ["Industrial Park Rd", "Harbor Way", "Commerce Blvd", "Mill Street", "Export Zone Ave", "Textile Lane", "Dockside Dr", "Warehouse Row"]
CITIES = [("Savannah", "GA", "31408"), ("Long Beach", "CA", "90802"), ("Newark", "NJ", "07114"), ("Houston", "TX", "77029"), ("Charlotte", "NC", "28206"),
          ("Seattle", "WA", "98134"), ("Memphis", "TN", "38118"), ("Columbus", "OH", "43217"), ("Laredo", "TX", "78045"), ("Norfolk", "VA", "23502")]
LAB_NAMES = ["Meridian Textile Testing Laboratory", "Apex Fibre Analysis Services", "Northbridge Quality Labs", "Clearwater Materials Testing", "Summit Textile Assurance"]


def make_packing_list(rng):
    """LANDSCAPE commercial invoice / packing list, ten numeric columns (v1 had portrait pages only)."""
    fam = pick(rng, SANS + ["consolas", "rockwell"])
    S = float(pick(rng, [1.0, 1.0, 1.15]))
    pg = Page(1754, 1240, S, _paper(rng))
    M = pg.px(60)
    name, place = supplier(rng)
    pg.text(M, pg.px(34), name, pg.f(fam, 36, True))
    pg.text(M, pg.px(84), f"{place}   Export licence EL-{int(rng.integers(10000, 99999))}", pg.f(fam, 21))
    xr = pg.w - M
    pg.text(xr, pg.px(34), "COMMERCIAL INVOICE / PACKING LIST", pg.f(fam, 30, True), anchor="ra")
    pg.text(xr, pg.px(80), f"Invoice No. INV-{int(rng.integers(2025, 2027))}-{int(rng.integers(100, 9999)):04d}   Date {int(rng.integers(2025, 2027))}-{int(rng.integers(1, 13)):02d}-{int(rng.integers(1, 29)):02d}", pg.f(fam, 21), anchor="ra")
    c = pick(rng, CITIES)
    y = pg.px(140)
    f21 = pg.f(fam, 21)
    pg.text(M, y, f"Consignee: {pick(rng, PREFIX)} Imports Inc., {int(rng.integers(100, 9999))} {pick(rng, STREETS)}, {c[0]}, {c[1]} {c[2]}", f21)
    pg.text(M, y + pg.px(36), f"Terms: {pick(rng, ['FOB', 'CIF', 'EXW', 'DAP'])} {pick(rng, PLACES).split(',')[0]}   Payment: {num_int(rng, 30, 90, 15)} days   PO-{int(rng.integers(2025, 2027))}-{int(rng.integers(100, 9999)):04d}", f21)
    heads = ["Line", "Style No.", "Description", "HS code", "Qty pcs", "Ctns", "N.W. kg", "G.W. kg", "Unit USD", "Amount USD"]
    wf = [0.05, 0.10, 0.20, 0.10, 0.09, 0.07, 0.09, 0.09, 0.10, 0.11]
    tw = pg.w - 2 * M
    ws = [int(tw * f) for f in wf]
    rh = pg.px(52)
    y += pg.px(100)
    fh, fc = pg.f(fam, 20, True), pg.f(fam, float(pick(rng, [20, 21, 22])))
    nrow = int(rng.integers(6, 10))
    rows, tot_q, tot_c, tot_a = [], 0, 0, 0.0
    for i in range(nrow):
        prod = pick(rng, PRODUCTS)
        q, up = num_int(rng, 120, 4800, 20), rng.uniform(2.2, 19.5)
        ppc = num_int(rng, 12, 72, 2)
        ct = max(1, q // ppc)
        nw = ct * rng.uniform(5, 15)
        rows.append([str(i + 1), style_code(rng), prod[0], hs_code(rng, prod), thousands(q), str(ct), f"{nw:.1f}", f"{nw * rng.uniform(1.06, 1.14):.1f}", f"{up:.2f}", f"{q * up:,.2f}"])
        tot_q += q; tot_c += ct; tot_a += q * up
    for r in range(nrow + 2):
        x0 = M
        for ci in range(len(heads)):
            w = ws[ci]
            if r == 0:
                pg.d.rectangle([x0, y, x0 + w, y + rh], fill=(222, 226, 232), outline=(80, 80, 80), width=max(1, pg.px(2)))
                pg.text(x0 + pg.px(6), y + pg.px(14), heads[ci], fh)
            elif r <= nrow:
                pg.d.rectangle([x0, y, x0 + w, y + rh], outline=(80, 80, 80), width=max(1, pg.px(2)))
                v = rows[r - 1][ci]
                if ci >= 4:
                    pg.text(x0 + w - pg.px(6), y + pg.px(14), v, fc, anchor="ra")
                else:
                    pg.text(x0 + pg.px(6), y + pg.px(14), v, fc)
            else:
                pg.d.rectangle([x0, y, x0 + w, y + rh], fill=(236, 236, 236), outline=(80, 80, 80), width=max(1, pg.px(2)))
                tv = {2: "TOTAL", 4: thousands(tot_q), 5: str(tot_c), 9: f"{tot_a:,.2f}"}.get(ci)
                if tv:
                    pg.text(x0 + pg.px(6), y + pg.px(14), tv, fh)
            x0 += w
        y += rh
    y += pg.px(40)
    pg.text(M, y, f"Country of origin: {pick(rng, COUNTRIES)}. Fibre content as per garment labels. Total {tot_c} cartons.", f21)
    pg.text(M, pg.h - pg.px(70), f"Signed for the exporter. Page 1 of 1. Form CI-{int(rng.integers(10, 99))}", pg.f(fam, 18))
    return (*pg.result(), dict(layout="packing_list", font=fam, scale=S, orientation="landscape"))


def make_test_report(rng):
    """Laboratory test report: results table with signed negative/decimal values, verdict column, conclusion paragraph."""
    fam = pick(rng, SANS + SERIF[:3])
    S = float(pick(rng, [1.0, 1.0, 1.2]))
    pg = Page(1240, 1754, S, _paper(rng))
    M = pg.px(70)
    prod = pick(rng, PRODUCTS)
    fibres = pick(rng, FIBRE_SETS)
    pg.d.rectangle([0, 0, pg.w, pg.px(110)], fill=pick(rng, [(226, 232, 240), (232, 238, 228), (240, 232, 226)]))
    pg.text(M, pg.px(20), pick(rng, LAB_NAMES), pg.f(fam, 36, True))
    pg.text(M, pg.px(70), f"Accredited test laboratory   Report No. TR-{int(rng.integers(2025, 2027))}-{int(rng.integers(1000, 99999))}", pg.f(fam, 20))
    y = pg.px(150)
    pg.text(M, y, "TEXTILE TEST REPORT", pg.f(fam, 32, True)); y += pg.px(60)
    f22 = pg.f(fam, 22)
    for k, v in [("Sample description", f"{prod[0]}, {pick(rng, COLOURS)}"), ("Style No.", style_code(rng)), ("Date received", f"{int(rng.integers(2025, 2027))}-{int(rng.integers(1, 13)):02d}-{int(rng.integers(1, 29)):02d}"),
                 ("Sample quantity", f"{num_int(rng, 2, 12)} pcs"), ("Buyer", f"{pick(rng, PREFIX)} {pick(rng, ['Brands', 'Retail', 'Outfitters'])}")]:
        pg.text(M, y, f"{k}: {v}", f22); y += pg.px(38)
    y += pg.px(20)
    heads = ["Test item", "Method", "Requirement", "Result", "Verdict"]
    wf = [0.30, 0.20, 0.20, 0.20, 0.10]
    ws = [int((pg.w - 2 * M) * f) for f in wf]
    rh = pg.px(60)
    fh, fc = pg.f(fam, 21, True), pg.f(fam, float(pick(rng, [20, 21, 22])))
    s1, s2 = rng.uniform(0.5, 4.0), rng.uniform(0.5, 4.0)
    tests = [("Fibre composition", "ISO 1833", "+/- 3 %", composition_text(rng, fibres)),
             ("Dimensional change length", "ISO 6330", "max -5.0 %", f"-{s1:.1f} %"),
             ("Dimensional change width", "ISO 6330", "max -5.0 %", f"-{s2:.1f} %"),
             ("Mass per unit area", "ISO 3801", f"{num_int(rng, 120, 400, 10)} gsm +/- 5 %", f"{num_int(rng, 120, 400, 5)} g/m2"),
             ("Colour fastness to washing", "ISO 105-C06", "min grade 4", f"grade {rng.integers(3, 5)}-{rng.integers(4, 6)}"),
             ("Colour fastness to rubbing dry", "ISO 105-X12", "min grade 4", f"grade {rng.integers(4, 6)}"),
             ("Pilling resistance", "ISO 12945-2", "min grade 3", f"grade {rng.integers(3, 6)}"),
             ("Tensile strength warp", "ISO 13934-1", "min 250 N", f"{num_int(rng, 260, 900)} N"),
             ("Seam slippage", "ISO 13936-2", "max 6 mm", f"{rng.uniform(1.0, 5.5):.1f} mm"),
             ("pH value", "ISO 3071", "4.0 - 8.5", f"{rng.uniform(5.0, 7.8):.1f}")]
    sel = [tests[i] for i in sorted(rng.permutation(len(tests))[: int(rng.integers(7, 10))])]
    for r in range(len(sel) + 1):
        x0 = M
        for ci in range(5):
            w = ws[ci]
            if r == 0:
                pg.d.rectangle([x0, y, x0 + w, y + rh], fill=(224, 228, 234), outline=(90, 90, 90), width=max(1, pg.px(2)))
                pg.text(x0 + pg.px(8), y + pg.px(16), heads[ci], fh)
            else:
                pg.d.rectangle([x0, y, x0 + w, y + rh], outline=(90, 90, 90), width=max(1, pg.px(2)))
                t = sel[r - 1]
                v = t[ci] if ci < 4 else "Pass"
                lines = pg.wrap(v, fc, w - pg.px(14))[:2]
                for j, ln in enumerate(lines):
                    pg.text(x0 + pg.px(8), y + pg.px(8) + j * round(fc.size * 1.2), ln, fc)
            x0 += w
        y += rh
    y += pg.px(40)
    pg.text(M, y, "Conclusion", pg.f(fam, 26, True)); y += pg.px(46)
    concl = (f"The submitted sample of {prod[0].lower()} meets all listed requirements. Testing was carried out between "
             f"{int(rng.integers(1, 12)):02d} and {int(rng.integers(13, 28)):02d} of the month of receipt at {num_int(rng, 20, 22)} C and {num_int(rng, 63, 67)} % relative humidity.")
    y = pg.para(M, y, concl, pg.f(fam, 22), pg.w - 2 * M)
    pg.text(M, pg.h - pg.px(90), f"This report relates only to the sample tested. Page 1 of {int(rng.integers(1, 4))}. Ref {int(rng.integers(100000, 999999))}", pg.f(fam, 18))
    return (*pg.result(), dict(layout="test_report", font=fam, scale=S))


def make_catalog_3col(rng):
    """Dense three-column catalogue, body text deliberately near the 8 pt @150 dpi floor (v1 layouts used larger text)."""
    fam = pick(rng, SANS + SERIF)
    S = float(pick(rng, [0.9, 1.0, 1.0]))
    pg = Page(1240, 1754, S, _paper(rng))
    M, gut = pg.px(60), pg.px(36)
    cw = (pg.w - 2 * M - 2 * gut) // 3
    name, place = supplier(rng)
    pg.text(M, pg.px(30), f"{name} - Spring Collection {int(rng.integers(2026, 2029))}", pg.f(fam, 32, True))
    pg.text(M, pg.px(76), f"{place}   www.{pick(rng, PREFIX).lower().replace(' ', '')}.example   Catalogue No. CAT-{int(rng.integers(100, 999))}", pg.f(fam, 20))
    y0 = pg.px(130)
    fn, fb = pg.f(fam, 21, True), pg.f(fam, float(pick(rng, [19, 20])))
    for col in range(3):
        x, y = M + col * (cw + gut), y0
        while True:
            prod = pick(rng, PRODUCTS)
            fib = pick(rng, FIBRE_SETS)
            entry = [f"{prod[0]}", f"Style {style_code(rng)}  HS {hs_code(rng, prod)}", f"Composition: {composition_text(rng, fib)}",
                     f"Weight {num_int(rng, 110, 450, 5)} gsm, width {num_int(rng, 140, 190, 5)} cm", f"Colours: {', '.join(rng.permutation(COLOURS)[:3])}",
                     f"MOQ {thousands(num_int(rng, 300, 6000, 100))} pcs   USD {rng.uniform(2.5, 21):.2f}   Lead time {num_int(rng, 25, 80, 5)} days"]
            need = pg.px(30)
            for i, ln in enumerate(entry):
                need += len(pg.wrap(ln, fn if i == 0 else fb, cw)) * round(fb.size * 1.3)
            if y + need > pg.h - pg.px(110):
                break
            for i, ln in enumerate(entry):
                f = fn if i == 0 else fb
                for sub in pg.wrap(ln, f, cw):
                    pg.text(x, y, sub, f); y += round(fb.size * 1.3)
            y += pg.px(26)
    pg.text(M, pg.h - pg.px(70), f"Prices ex works. All specifications subject to change. Page {int(rng.integers(1, 9))} of {int(rng.integers(9, 20))}", pg.f(fam, 18))
    return (*pg.result(), dict(layout="catalog_3col", font=fam, scale=S))


def make_shipping_label(rng):
    """4x6-style shipping label: uppercase address blocks (street numbers/ZIP), big carton counter, barcode graphic."""
    fam = pick(rng, ["arial", "arialnarrow", "verdana", "tahoma", "consolas", "lucidasans", "rockwell", "calibri"])
    S = float(pick(rng, [1.0, 1.0, 1.25]))
    pg = Page(int(rng.integers(600, 680)), int(rng.integers(880, 960)), S, (255, 255, 255), ink=(5, 5, 5))
    m = pg.px(18)
    pg.d.rectangle([m, m, pg.w - m, pg.h - m], outline=pg.ink, width=max(2, pg.px(4)))
    x = pg.px(40)
    y = pg.px(36)
    nm, pl = supplier(rng)
    c = pick(rng, CITIES)
    f_s, f_m, f_l = pg.f(fam, 21), pg.f(fam, 25, True), pg.f(fam, 54, True)
    pg.text(x, y, "FROM:", f_s); y += pg.px(32)
    for ln in (nm.upper(), pl.upper()):
        for sub in pg.wrap(ln, f_m, pg.w - 2 * x):
            pg.text(x, y, sub, f_m); y += pg.px(36)
    pg.d.line([m, y + pg.px(8), pg.w - m, y + pg.px(8)], fill=pg.ink, width=max(2, pg.px(3)))
    y += pg.px(26)
    pg.text(x, y, "SHIP TO:", f_s); y += pg.px(34)
    f_a = pg.f(fam, 30, True)
    for ln in (f"{pick(rng, PREFIX).upper()} IMPORTS INC.", f"{int(rng.integers(100, 9999))} {pick(rng, STREETS).upper()}", f"{c[0].upper()}, {c[1]} {c[2]}", "USA"):
        for sub in pg.wrap(ln, f_a, pg.w - 2 * x):
            pg.text(x, y, sub, f_a); y += pg.px(44)
    pg.d.line([m, y + pg.px(8), pg.w - m, y + pg.px(8)], fill=pg.ink, width=max(2, pg.px(3)))
    y += pg.px(28)
    a, b = int(rng.integers(1, 30)), int(rng.integers(30, 120))
    pg.text(x, y, f"CTN {a} OF {b}", f_l); y += pg.px(78)
    for ln in (f"PO {int(rng.integers(4500000000, 4599999999))}", f"STYLE {style_code(rng)}   QTY {num_int(rng, 12, 72, 2)} PCS", f"G.W. {rng.uniform(9, 24):.1f} KG   MADE IN {pick(rng, COUNTRIES).upper()}"):
        pg.text(x, y, ln, f_m); y += pg.px(38)
    bx = x
    for _ in range(60):
        bw = int(rng.integers(1, 4)) * max(1, pg.px(2))
        if bx + bw > pg.w - x:
            break
        pg.d.rectangle([bx, pg.h - pg.px(200), bx + bw, pg.h - pg.px(80)], fill=(0, 0, 0)); bx += bw + int(rng.integers(2, 5)) * max(1, pg.px(1))
    pg.text(x, pg.h - pg.px(70), f"SSCC {int(rng.integers(10 ** 9, 10 ** 10 - 1))}{int(rng.integers(10 ** 9, 10 ** 10 - 1))}", pg.f(fam, 21))
    return (*pg.result(), dict(layout="shipping_label", font=fam, scale=S))


NEW_LAYOUTS = [make_packing_list, make_test_report, make_catalog_3col, make_shipping_label]
LABEL_LIKE = ("garment_label", "hangtag", "carton_mark", "shipping_label")


SPEC_MAKERS = [make_spec_table, make_size_bom, make_two_column]
LABEL_MAKERS = [make_garment_label, make_hangtag, make_carton_mark]


# ---- out-of-scope generators --------------------------------------------------
HAND_FONTS = [("Inkfree.ttf", 54), ("LHANDW.TTF", 50), ("segoepr.ttf", 46), ("BRUSHSCI.TTF", 58), ("MTCORSVA.TTF", 56), ("FREESCPT.TTF", 52),
              ("segoesc.ttf", 50), ("SCRIPTBL.TTF", 52)]


def make_handwriting(rng, k: int):
    path, size = HAND_FONTS[k % len(HAND_FONTS)]
    f = _font(path, size)
    W, H = 1100, 700
    ink = pick(rng, [(25, 40, 120), (20, 20, 20), (60, 30, 100)])
    img = Image.new("RGB", (W, H), pick(rng, [(250, 246, 232), (255, 255, 255)]))
    d = ImageDraw.Draw(img)
    for yy in range(110, H, 78):
        d.line([40, yy, W - 40, yy], fill=(180, 190, 215), width=2)
    prod = pick(rng, PRODUCTS)
    fibres = pick(rng, FIBRE_SETS)
    lines = [f"Style {style_code(rng)}", composition_text(rng, fibres), f"{num_int(rng, 120, 400, 5)} gsm  {prod[0]}", f"Ship {int(rng.integers(1, 29))} Mar  qty {num_int(rng, 100, 2000, 50)}"]
    y = 40
    for ln in lines:
        x = 50
        for ch in ln:
            tile = Image.new("RGBA", (size * 2, size * 2), (0, 0, 0, 0))
            ImageDraw.Draw(tile).text((size // 2, size // 3), ch, font=f, fill=ink + (255,))
            tile = tile.rotate(float(rng.uniform(-9, 9)), resample=Image.BICUBIC)
            img.paste(tile, (int(x - size // 2), int(y + rng.integers(-5, 6))), tile)
            x += d.textlength(ch, font=f) * float(rng.uniform(0.92, 1.1))
        y += 78
    return img, "\n".join(lines), dict(layout="handwriting", font=path)


FOREIGN = {
    "fr": ("arial", ["Fiche technique du produit", "Composition : 65 % polyester 35 % coton", "Poids du tissu : {gsm} g/m2", "Largeur : {w} cm",
                     "Code SH : {hs}", "Quantité minimale : {moq} pièces", "Délai de livraison : {d} jours", "Lavage en machine à 30 degrés. Ne pas utiliser d'agent de blanchiment."]),
    "de": ("calibri", ["Technisches Datenblatt", "Zusammensetzung: 80 % Wolle 20 % Polyamid", "Flächengewicht: {gsm} g/m2", "Breite: {w} cm",
                       "Zolltarifnummer: {hs}", "Mindestbestellmenge: {moq} Stück", "Lieferzeit: {d} Tage", "Maschinenwäsche bei 30 Grad. Nicht bleichen."]),
    "es": ("verdana", ["Ficha técnica del producto", "Composición: 95 % algodón 5 % elastano", "Peso del tejido: {gsm} g/m2", "Ancho: {w} cm",
                       "Código SA: {hs}", "Cantidad mínima: {moq} unidades", "Plazo de entrega: {d} días", "Lavar a máquina a 30 grados. No usar lejía."]),
    "it": ("tahoma", ["Scheda tecnica del prodotto", "Composizione: 55 % lino 45 % cotone", "Peso del tessuto: {gsm} g/m2", "Larghezza: {w} cm",
                      "Codice SA: {hs}", "Quantità minima: {moq} pezzi", "Tempi di consegna: {d} giorni", "Lavaggio in lavatrice a 30 gradi. Non candeggiare."]),
    "pt": ("verdana", ["Ficha técnica do produto", "Composição: 60 % algodão 40 % poliéster", "Peso do tecido: {gsm} g/m2", "Largura: {w} cm",
                       "Código SH: {hs}", "Quantidade mínima: {moq} peças", "Prazo de entrega: {d} dias", "Lavar à máquina a 30 graus. Não usar lixívia."]),
    "ru": ("arial", ["Технический паспорт изделия", "Состав: 65 % полиэстер 35 % хлопок", "Плотность ткани: {gsm} г/м2", "Ширина: {w} см",
                     "Код ТН ВЭД: {hs}", "Минимальный заказ: {moq} шт.", "Срок поставки: {d} дней", "Машинная стирка при 30 градусах. Не отбеливать."]),
    "zh": ("MSYH", ["产品技术规格表 Technical Specification", "成分 Composition: 65% 涤纶 35% 棉", "面料克重: {gsm} 克/平方米", "幅宽: {w} 厘米",
                    "海关编码 HS: {hs}", "最小起订量: {moq} 件", "交货期: {d} 天", "机洗30度 不可漂白"]),
}


def make_foreign(rng, lang: str):
    fam, tmpl = FOREIGN[lang]
    path = ("msyh.ttc" if fam == "MSYH" else FAMILIES[fam][0])
    f = _font(path, 30)
    fb = _font("msyhbd.ttc" if fam == "MSYH" else FAMILIES[fam][1], 40)
    img = Image.new("RGB", (1240, 1000), (255, 255, 255))
    d = ImageDraw.Draw(img)
    lines = [t.format(gsm=num_int(rng, 120, 400, 5), w=num_int(rng, 140, 190, 5), hs=f"{pick(rng, PRODUCTS)[1][0]}", moq=thousands(num_int(rng, 300, 6000, 100)), d=num_int(rng, 25, 80, 5)) for t in tmpl]
    y = 60
    truth = []
    for i, ln in enumerate(lines):
        d.text((70, y), ln, font=fb if i == 0 else f, fill=(15, 15, 15))
        truth.append(ln)
        y += 88 if i == 0 else 62
    return img, "\n".join(truth), dict(layout=f"foreign_{lang}", font=path)


def make_blank(rng, k: int):
    W, H = 1240, 1754
    if k == 0:
        img = Image.new("RGB", (W, H), (255, 255, 255))
    elif k == 1:
        a = np.full((H, W, 3), 244, dtype=np.float32) + rng.normal(0, 4, (H, W, 1)).astype(np.float32)
        img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")
    else:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        a = (236 - 70 * (xx / W))[..., None] * np.ones((1, 1, 3), np.float32) + rng.normal(0, 3, (H, W, 1)).astype(np.float32)
        img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")
    return img, "", dict(layout="blank")
