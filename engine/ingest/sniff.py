from . import IngestError
def sniff(data):
    if data.startswith(b'%PDF-'): return 'application/pdf'
    if data.startswith(b'\x89PNG\r\n\x1a\n'): return 'image/png'
    if data.startswith(b'\xff\xd8\xff'): return 'image/jpeg'
    if data[:4] == b'RIFF' and data[8:12] == b'WEBP': return 'image/webp'
    try:
        data.decode('utf-8')
        if b'\0' not in data: return 'text/plain'
    except UnicodeDecodeError: pass
    raise IngestError(415, 'Unsupported source type.')
