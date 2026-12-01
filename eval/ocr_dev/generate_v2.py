"""Representative builder set. Freeze before tuning; never accesses evaluator data."""
from pathlib import Path
from io import BytesIO
import hashlib
import json
import random
import textwrap
from contextlib import closing
import numpy as np
import pypdfium2 as pdfium
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

ROOT = Path(__file__).resolve().parent
SOURCES = {
    'usgs-conductance': 'https://pubs.usgs.gov/tm/09/a6.3/tm9-a6_3.pdf',
    'epa-ph': 'https://www.epa.gov/system/files/documents/2025-09/ph-fact-sheet.pdf',
    'doe-fuelcells': 'https://www1.eere.energy.gov/hydrogenandfuelcells/pdfs/fct_h2_fuelcell_factsheet.pdf',
    'epa-nutrients': 'https://www.epa.gov/system/files/documents/2021-07/parameter-factsheet_nutrients.pdf',
    'epa-metals': 'https://www.epa.gov/system/files/documents/2022-01/parameter-factsheet_metals_508.pdf',
    'epa-ph-parameter': 'https://www.epa.gov/system/files/documents/2021-07/parameter-factsheet_ph.pdf',
}
PROFILES = ('clean', 'rotation90', 'rotation180', 'rotation270', 'skew8', 'skew-7',
            'blur', 'noise', 'jpeg30', 'jpeg70', 'low_contrast', 'shadow', 'perspective', 'combined')


def degrade(image, profile, seed):
    rng = np.random.default_rng(seed)
    if profile.startswith('rotation'):
        image = image.rotate(int(profile[8:]), expand=True)
    if profile.startswith('skew'):
        image = image.rotate(float(profile[4:]), expand=True, fillcolor='white', resample=Image.Resampling.BICUBIC)
    if profile in ('blur', 'combined'):
        image = image.filter(ImageFilter.GaussianBlur(.55))
    if profile in ('noise', 'combined'):
        pixels = np.asarray(image).astype(float)
        pixels += rng.normal(0, 7, pixels.shape)
        image = Image.fromarray(np.clip(pixels, 0, 255).astype('uint8'))
    if profile in ('shadow', 'combined'):
        pixels = np.asarray(image).astype(float)
        shading = .65 + .35 * np.linspace(0, 1, image.width)
        image = Image.fromarray(np.clip(pixels * shading[None, :, None], 0, 255).astype('uint8'))
    if profile in ('low_contrast', 'combined'):
        image = ImageEnhance.Contrast(image).enhance(.3 if profile == 'low_contrast' else .65)
    if profile == 'perspective':
        image = image.transform(image.size, Image.Transform.PERSPECTIVE,
                                (1, .018, -12, .008, 1, -6, .000015, -.000009),
                                Image.Resampling.BICUBIC, fillcolor='white')
    stream = BytesIO()
    image.save(stream, format='JPEG' if profile.startswith('jpeg') or profile == 'combined' else 'PNG',
               quality=int(profile[4:]) if profile.startswith('jpeg') else 45)
    return stream.getvalue()


def synthetic(index):
    rng = random.Random(902817 + index)
    font_name = ('arial.ttf', 'times.ttf', 'cour.ttf', 'calibri.ttf', 'verdana.ttf', 'tahoma.ttf', 'georgia.ttf')[index % 7]
    size = (17, 20, 24, 28)[index % 4]  # 8.16 pt and up at 150 dpi
    font = ImageFont.truetype(font_name, size)
    lines = [f'Supplier specification {index + 130}', f'Style ST-{7100 + index} Lot TS-2024-{1800 + index}',
             f'Composition {61 + index % 20}% cotton {39 - index % 20}% polyester',
             f'Nominal weight {180 + index}gsm Tolerance {rng.randrange(2, 9)}.5%',
             f'Mass {150 + index} g/m2 Net {index % 8 + 1}.75 kg',
             f'HS reference 6110.{20 + index} Sample {index % 9 + 1}',
             f'Width {120 + index}.5 cm Length {90 + index}.25 cm',
             f'Test ratio {index % 5 + 1}-{index % 5 + 2} Thickness 0.{index + 12} mm',
             f'Batch count {index % 7 + 1} Packs {index + 32} Units {index + 129}',
             'Dry clean only. Verify all printed measurements.',
             'These values describe the sample supplied for inspection.',
             'Refer to the original sheet before making a decision.']
    # Columns and tables with enough room for all glyphs; no hidden/clipped truth.
    image = Image.new('RGB', (1700, 1800), 'white')
    draw = ImageDraw.Draw(image)
    columns = index % 3 == 1
    positions = [55, 55]
    for j, line in enumerate(lines):
        x = 45 + (820 if columns and j >= 6 else 0)
        column = int(columns and j >= 6)
        y = positions[column]
        width = 770 if columns else 1580
        wrapped = textwrap.wrap(line, max(15, int(width / font.getlength('M'))))
        for part in wrapped:
            draw.text((x, y), part, fill='black', font=font)
            y += size * 1.6
        positions[column] = y + 20
        if index % 3 == 2:
            draw.line((30, positions[column] - 8, 1650, positions[column] - 8), fill='#aaaaaa')
    return image, '\n'.join(lines)


def generate():
    target = ROOT / 'items_v2'
    target.mkdir(exist_ok=True)
    items = []
    source_metadata = []
    def add(image, truth, profile, source, split, **metadata):
        ident = f'v2-{len(items):03}'
        data = degrade(image, profile, 51211 + len(items))
        filename = f'items_v2/{ident}.png' if data.startswith(b'\x89PNG') else f'items_v2/{ident}.jpg'
        (ROOT / filename).write_bytes(data)
        items.append(dict(id=ident, file=filename, truth=truth, truth_sha256=hashlib.sha256(truth.encode()).hexdigest(),
                          sha256=hashlib.sha256(data).hexdigest(), source=source, split=split,
                          degradation=profile, **metadata))
    for source_id, url in SOURCES.items():
        path = ROOT / 'sources' / (source_id + '.pdf')
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        source_metadata.append(dict(file=str(path.relative_to(ROOT)), url=url, sha256=digest,
                                    licence='US federal government work, public domain (17 USC 105)'))
        with pdfium.PdfDocument(path) as document:
            for p in range(len(document)):
                with closing(document[p]) as page:
                    with closing(page.get_textpage()) as tp:
                        truth = tp.get_text_range().replace('\r\n', '\n')
                    # TOC leaders are fused to page numbers in this PDF's text
                    # layer; exclude those pages before any tuning/held-out run.
                    if len(truth.split()) < 60 or '........' in truth or p < 2 and source_id == 'usgs-conductance':
                        continue
                    # Unique source pages across splits. Do not tune on test pages.
                    split = 'train' if p % 2 == 0 else 'test'
                    scale = min(150 / 72, 2500 / max(page.get_width(), page.get_height()))
                    bitmap = page.render(scale=scale)
                    image = bitmap.to_pil().convert('RGB'); bitmap.close()
                    profile = PROFILES[len(items) % len(PROFILES)]
                    add(image, truth, profile, 'real-document-derived', split,
                        source_id=source_id, source_url=url, source_sha256=digest, page=p + 1,
                        truth_method='entire clean PDF text layer; no OCR truth or text repair')
    for index in range(56):
        image, truth = synthetic(index)
        # Every profile appears in both splits; unique content and seed per item.
        split = 'train' if index < 28 else 'test'
        add(image, truth, PROFILES[index % len(PROFILES)], 'synthetic', split,
            font=('arial', 'times', 'courier', 'calibri', 'verdana', 'tahoma', 'georgia')[index % 7])
    (ROOT / 'manifest-v2.json').write_text(json.dumps(items, indent=2), encoding='utf-8')
    (ROOT / 'sources-v2.json').write_text(json.dumps(source_metadata, indent=2), encoding='utf-8')
    print({split: {source: sum(i['split'] == split and i['source'] == source for i in items)
                   for source in ('synthetic', 'real-document-derived')} for split in ('train', 'test')})


if __name__ == '__main__':
    generate()
