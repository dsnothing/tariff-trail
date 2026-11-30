import asyncio
from io import BytesIO
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from PIL import Image, ImageOps, ImageFilter
from winrt.windows.media.ocr import OcrEngine
from winrt.windows.globalization import Language
from winrt.windows.storage.streams import DataWriter
from winrt.windows.graphics.imaging import SoftwareBitmap, BitmapPixelFormat
from eval.ocr_dev.score import score
from engine.ingest.ocr import _prepare, _quality
import json

async def run():
 engine=OcrEngine.try_create_from_language(Language('en-US'))
 items=json.load(open('eval/ocr_dev/manifest.json'))
 for index in (23,35,47,59,71):
  it=items[index]; image=Image.open('eval/ocr_dev/'+it['file']).convert('L')
  if index==2:image=image.rotate(180,expand=True)
  for factor in (.75,1.0):
   im=_prepare(Path('eval/ocr_dev/'+it['file']).read_bytes(),10000)
   im=im.resize((round(im.width*factor),im.height),Image.Resampling.LANCZOS)
   for filt in ('gray','sharpen'):
    px=im if filt=='gray' else im.point(lambda v:255 if v>150 else 0) if filt=='binary' else im.filter(ImageFilter.UnsharpMask(radius=1,percent=180,threshold=3)) if filt=='sharpen' else im.filter(ImageFilter.MinFilter(3)) if filt=='min' else im.filter(ImageFilter.MaxFilter(3))
    writer=DataWriter();writer.write_bytes(px.convert('RGBA').tobytes('raw','BGRA'))
    b=SoftwareBitmap.create_copy_from_buffer(writer.detach_buffer(),BitmapPixelFormat.BGRA8,px.width,px.height)
    r=await engine.recognize_async(b);text='\n'.join(l.text for l in r.lines); b.close(); writer.close()
    s=score(it['truth'],text)
    print(index,factor,filt,s['passed'],round(s['f1'],3),round(_quality(text),3),s['missing_critical'],ascii(text.split('\n')[1:4]),flush=True)
asyncio.run(run())
