import hashlib
from datetime import datetime,timezone
from uuid import uuid4
from contracts.models import SourceDocument
from . import IngestError
from .sniff import sniff

def _ingest(data,filename=None,media=None,requested_url=None,source_url=None,client=None):
    if not data: raise IngestError(400,'Source is empty.')
    if len(data)>8*1024*1024: raise IngestError(413,'Source exceeds 8 MB.')
    media=media or sniff(data)
    from email.message import Message
    header=Message(); header['content-type']=media
    charset=header.get_content_charset() or 'utf-8'
    media=header.get_content_type()
    fields={}
    if media=='application/pdf':
        from .pdf import extract
        fields=extract(data,client)
    elif media.startswith('image/'):
        from .photo import extract
        fields=extract(data,media,client)
    else:
        try: text=data.decode(charset)
        except (LookupError,UnicodeError): raise IngestError(415,'Source must be UTF-8 text.') from None
        if '\0' in text: raise IngestError(415,'Unsupported source type.')
        if media=='text/html':
            from .html import to_text
            text=to_text(text)
        fields=dict(text=text,origin='url_page' if requested_url else 'uploaded_text',derivation=dict(method='html_to_text' if media=='text/html' else 'none'))
    if len(fields['text'])>200000: raise IngestError(413,'Extracted text exceeds the limit.')
    if not fields['text'].strip(): raise IngestError(422,'Source contains no readable text.')
    return SourceDocument(doc_id=uuid4().hex,kind=fields.pop('kind','supplier_spec'),filename=filename,sha256=hashlib.sha256(data).hexdigest(),received_at=datetime.now(timezone.utc),trusted=False,media_type=media,byte_size=len(data),has_original=True,requested_url=requested_url,source_url=source_url,**fields)


def ingest(*args, **kwargs):
    try:
        return _ingest(*args, **kwargs)
    except IngestError:
        raise
    except Exception:
        raise IngestError(422, 'Unreadable source.') from None
