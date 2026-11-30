"""Builder-only reproducible synthetic development data. No external/evaluator input."""
from io import BytesIO
from pathlib import Path
import hashlib
import json
import random
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

ROOT = Path(__file__).resolve().parent
DEGRADATIONS = ('clean', 'rotation90', 'rotation180', 'rotation270', 'skew7', 'skew-6',
                'blur', 'noise', 'jpeg', 'low_contrast', 'small_text', 'combined')
FIBRES = ('cotton', 'polyester', 'nylon', 'viscose', 'wool', 'linen')


def render(index, degradation='clean'):
    rng = random.Random(731400 + index)
    font_name = ('arial.ttf', 'times.ttf', 'cour.ttf')[index % 3]
    size = 18 if degradation == 'small_text' else 30
    font = ImageFont.truetype(font_name, size)
    line_height = int(size * 1.7)
    fibre = FIBRES[index % len(FIBRES)]
    lines = [f'Product specification - Item {index + 21}',
             f'Style ST-{4400 + index} textile sample',
             f'Composition: 65% {fibre} 35% polyamide',
             f'Fabric weight: {170 + index} gsm',
             f'Width: {120 + index} cm Length: {80 + index} cm',
             f'Net weight: {index + 2}.5 kg',
             'Machine wash cold. Do not bleach.',
             'Supplier confirms printed specifications.']
    layout = ('label', 'table', 'columns')[index // 3 % 3]
    image = Image.new('RGB', (1700, 900), 'white')
    draw = ImageDraw.Draw(image)
    if layout == 'columns':
        for j, line in enumerate(lines):
            x = 40 if j < 4 else 880
            y = 50 + (j % 4) * line_height
            draw.text((x, y), line, font=font, fill='black')
    else:
        for j, line in enumerate(lines):
            y = 35 + j * line_height
            draw.text((45, y), line, font=font, fill='black')
            if layout == 'table':
                draw.line((25, y + size + 13, 1580, y + size + 13), fill=(140,140,140), width=1)
    if degradation.startswith('rotation'):
        image = image.rotate(int(degradation[8:]), expand=True)
    if degradation.startswith('skew'):
        image = image.rotate(float(degradation[4:]), expand=True, fillcolor='white', resample=Image.Resampling.BICUBIC)
    if degradation in ('blur', 'combined'):
        image = image.filter(ImageFilter.GaussianBlur(.65))
    if degradation in ('noise', 'combined'):
        draw = ImageDraw.Draw(image)
        for _ in range(6500):
            x, y = rng.randrange(image.width), rng.randrange(image.height)
            shade = rng.randrange(125, 255)
            draw.point((x, y), fill=(shade, shade, shade))
    if degradation in ('low_contrast', 'combined'):
        image = ImageEnhance.Contrast(image).enhance(.25)
    stream = BytesIO()
    fmt = 'JPEG' if degradation in ('jpeg', 'combined') else 'PNG'
    image.save(stream, format=fmt, quality=40)
    return stream.getvalue(), '\n'.join(lines), layout


def generate():
    target = ROOT / 'items'
    target.mkdir(exist_ok=True)
    items = []
    for i in range(72):
        degradation = DEGRADATIONS[i % len(DEGRADATIONS)]
        data, truth, layout = render(i, degradation)
        name = f'item-{i:03}.png' if data.startswith(b'\x89PNG') else f'item-{i:03}.jpg'
        (target / name).write_bytes(data)
        items.append(dict(id=f'dev-{i:03}', file='items/' + name, truth=truth, source='synthetic',
                          degradation=degradation, layout=layout, sha256=hashlib.sha256(data).hexdigest()))
    (ROOT / 'manifest.json').write_text(json.dumps(items, indent=2), encoding='utf-8')
    return items


if __name__ == '__main__':
    generate()
