"""Render the actual frozen held-out measurements, without rerunning OCR."""
from pathlib import Path
import json
import html

ROOT = Path(__file__).resolve().parent


def run():
    final = json.loads((ROOT / 'test-final-v3.json').read_text())
    base = json.loads((ROOT / 'test-windows-v3.json').read_text())
    pdf = json.loads((ROOT / 'test-pdf-v3.json').read_text())
    stress = json.loads((ROOT / 'stress-2500-v3.json').read_text())
    s = final['summary']; b = base['summary']
    def pct(value): return f'{100*value:.2f}%'
    def interval(value): return f'{pct(value[0])}–{pct(value[1])}'
    lines = [
        '# Representative local OCR development measurement', '',
        '**The locked 95% goal is not met.** This is builder-held-out development evidence, not independent evaluation.', '',
        f"Frozen held-out split: {s['passes']}/{s['n']} ({pct(s['rate'])}); Wilson 95% {interval(s['wilson95'])}.",
        f"Windows-only ablation on the identical pixels: {b['passes']}/{b['n']} ({pct(b['rate'])}). The secondary engine wins 11 paired items and loses one.", '',
        f"Availability {pct(s['availability'])}; p50/p95 {s['p50']:.3f}/{s['p95']:.3f} seconds. No errors, timeouts, or rejected in-scope images.",
        f"Mean order-sensitive CER {pct(s['mean_cer'])}; aggregate critical-token recall {pct(s['critical_recall'])}. Five items fail F1; 21 miss critical tokens.", '',
        '| Source | n | Windows passes | Final passes | Final rate | Wilson 95% | CER | Critical recall | p95 seconds |',
        '|---|---:|---:|---:|---:|---|---:|---:|---:|',
    ]
    for name, group in s['breakdown']['source'].items():
        baseline = b['breakdown']['source'][name]
        lines.append(f"| {name} | {group['n']} | {baseline['passes']} | {group['passes']} | {pct(group['rate'])} | {interval(group['wilson95'])} | {pct(group['mean_cer'])} | {pct(group['critical_recall'])} | {group['p95']:.3f} |")
    lines += ['', '| Degradation | n | Passes | Rate | Wilson 95% | Availability | CER | Critical recall | p50 / p95 seconds |',
              '|---|---:|---:|---:|---|---:|---:|---:|---:|']
    for name, group in s['breakdown']['degradation'].items():
        lines.append(f"| {name} | {group['n']} | {group['passes']} | {pct(group['rate'])} | {interval(group['wilson95'])} | {pct(group['availability'])} | {pct(group['mean_cer'])} | {pct(group['critical_recall'])} | {group['p50']:.3f} / {group['p95']:.3f} |")
    p = pdf['summary']
    lines += ['', '## Scanned PDF ingestion and large-image check', '',
              f"Eight preselected held-out federal page images were embedded in image-only PDFs, then ingested through pdf.extract: {p['passes']}/{p['n']} passes ({pct(p['rate'])}; Wilson {interval(p['wilson95'])}).",
              f"PDF availability {pct(p['availability'])}; p50/p95 {p['p50']:.3f}/{p['p95']:.3f} seconds; CER {pct(p['mean_cer'])}; critical recall {pct(p['critical_recall'])}. This remains a substantial accuracy gap.",
              f"Separate latency-only stress check: {stress['available']}/{stress['n']} real training pages at exactly 2500 pixels on the long edge returned without error; p50/p95 {stress['p50']:.3f}/{stress['p95']:.3f} seconds.", '',
              '## Method and limitations', '',
              '- Manifest v3 has 97 unique images: 41 full real-document-derived pages from six EPA/USGS/DOE federal PDFs and 56 synthetic printed spec sheets. Training is 49; held-out test is 48 (20 real, 28 synthetic). Real means rendered/degraded PDF pages, not physical camera scans.',
              '- Source PDFs, full clean-layer truth, rendered pixels and model weights are SHA-256 pinned. Sources and public-domain attribution are in sources-v2.json. Only the allowed federal agency source pools were used.',
              '- Body fonts include Arial, Times, Courier, Calibri, Verdana, Tahoma and Georgia down to 17 pixels (8.16 pt at 150 dpi). Profiles include all quarter-turn rotations, +8/-7 degree skew, blur, Gaussian noise, JPEG q30/q70, low contrast, shadows, perspective and combined degradation.',
              '- An initial table-renderer bug put rules through the following row. It was corrected before any held-out OCR call. Manifest v3 fixes those pixels with unchanged text/splits. Early v2 experiments are provisional and must not be compared to final v3 results as an engine-only gain. Table-of-contents pages with fused leader/page-number text layers were excluded before tuning.',
              '- The engine was frozen in engine-freeze-v3.json before either held-out ablation. No recognition code or threshold changed after scoring began. Training-only evidence is in train-final-v3.json. The core file hashes were rechecked afterward.',
              '- Every output line comes verbatim from Windows OCR or the bundled RapidOCR pixel read. Selection uses numeric content detected by Windows, recognizer confidence >=0.98, and line coverage. No truth, dictionary repair, numeric edits, provider calls, or runtime weight downloads participate.',
              '- Networking was blocked in-process before OCR imports by replacing socket connect/connect_ex/create_connection/getaddrinfo. The same block covered image scoring, PDF scoring and the 2500-pixel stress check.',
              '- score.py implements NFKC/lowercase/edge-punctuation normalization, bag-of-words multiset F1, all exact whole critical tokens, rejection failure, CER and Wilson intervals. Critical selection conservatively includes every whole token containing a digit plus the locked fibre/unit lists, including document references/URLs with digits.',
              '- There are related pages from the same six documents across splits. The sample is small, and its Wilson interval does not account for clustering by source document. No physical scans, handwriting or mixed-language accuracy claim is made. The independent evaluation pools were never accessed.',
              '- Full-page exact critical-token fidelity is still poor, especially tiny standalone numerals, scientific notation, compound ranges and reference strings. Neither development rate supports a 95% product claim.', '',
              '## Reproduction', '',
              '```powershell',
              '.venv/Scripts/python eval/ocr_dev/run_v2.py --split test --engine windows --out test-windows-v3.json',
              '.venv/Scripts/python eval/ocr_dev/run_v2.py --split test --engine current --out test-final-v3.json',
              '.venv/Scripts/python eval/ocr_dev/run_pdf_v3.py',
              '.venv/Scripts/python eval/ocr_dev/stress_2500_v3.py',
              '.venv/Scripts/python eval/ocr_dev/report_v3.py',
              '```', '',
              'The pinned corpus is the reproducible input; retain manifest-v3.json and its image files. generate_v2.py documents construction, and repair_tables_v3.py documents the pre-test correction. Historical easy-set results are retained solely as prior evidence.', '']
    (ROOT / 'REPORT-v3.md').write_text('\n'.join(lines), encoding='utf-8')
    bars = []
    for label, group, color in [('Windows only', b, 'var(--chart-2)'), ('Windows + local line rereads', s, 'var(--chart-1)')]:
        bars.append(f'<div class="row"><div class="label">{label}</div><div class="track"><div class="bar" style="width:{100*group["rate"]}%;background:{color}"></div></div><b>{group["passes"]}/{group["n"]}</b></div>')
    snippet = '''<!doctype html><meta charset="utf-8"><style>
body{font:14px var(--font-sans);color:var(--foreground)}p{line-height:1.5}.row{display:grid;grid-template-columns:200px 1fr 48px;align-items:center;gap:12px;margin:18px 0}.track{height:25px;background:var(--secondary);position:relative}.track:after{content:'';position:absolute;left:95%;top:-5px;height:35px;border-left:2px dashed var(--warning)}.bar{height:25px}.note{color:var(--muted-foreground)}@media(max-width:500px){.row{grid-template-columns:130px 1fr 42px;gap:8px}}
</style>'''
    snippet += '<p><strong>Held-out OCR: 27 of 48 pages passed.</strong> The locked 95% goal remains unmet.</p>'
    snippet += ''.join(bars)
    snippet += f'<p class="note">Dashed marker: 95% goal. Final pass rate {pct(s["rate"])}; Wilson 95% {interval(s["wilson95"])}. Real pages 6/20; synthetic sheets 21/28. No errors or timeouts; p95 {s["p95"]:.2f}s. Identical frozen pixels, networking blocked.</p>'
    (ROOT / 'comparison-v3.html').write_text(snippet, encoding='utf-8')


if __name__ == '__main__': run()
