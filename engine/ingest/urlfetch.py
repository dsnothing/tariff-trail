"""Validate every DNS answer, then connect directly to a pinned address."""
import http.client
import ipaddress
import socket
import ssl
import time
import queue
import threading
from urllib.parse import urlsplit, urljoin
from . import IngestError
ALLOWED = {'text/html','text/plain','application/pdf','image/png','image/jpeg','image/webp'}
def public(address):
    ip=ipaddress.ip_address(address)
    if not ip.is_global or ip.is_multicast or ip.is_reserved: return False
    if isinstance(ip,ipaddress.IPv6Address):
        if ip.ipv4_mapped: return public(str(ip.ipv4_mapped))
        if ip.sixtofour: return public(str(ip.sixtofour))
        if ip.teredo or ip in ipaddress.ip_network('fec0::/10'): return False
        if ip in ipaddress.ip_network('64:ff9b::/96'): return public(str(ipaddress.IPv4Address(int(ip)&0xffffffff)))
        if ip in ipaddress.ip_network('64:ff9b:1::/48'): return False
    return True

def connection(scheme,host,port,ip,timeout):
    conn=http.client.HTTPConnection(host,port,timeout=timeout)
    sock=socket.socket(socket.AF_INET6 if ':' in ip else socket.AF_INET,socket.SOCK_STREAM)
    try:
        sock.settimeout(timeout); sock.connect((ip,port))
        if scheme=='https': sock=ssl.create_default_context().wrap_socket(sock,server_hostname=host)
        conn.sock=sock
        return conn
    except BaseException:
        sock.close(); raise

def fetch(url, resolver=None, connection_factory=None, deadline_s=10):
    resolver=resolver or socket.getaddrinfo; factory=connection_factory or connection
    deadline=time.monotonic()+deadline_s
    try:
        for hop in range(4):
            parsed=urlsplit(url)
            host=parsed.hostname
            port=parsed.port or (443 if parsed.scheme=='https' else 80)
            if parsed.scheme not in ('http','https') or not host or parsed.username is not None or parsed.password is not None or port not in (80,443):
                raise IngestError(422,'URL is not allowed.')
            results=queue.Queue(maxsize=1)
            def resolve(host=host, port=port, results=results):
                try: results.put((True,resolver(host,port,type=socket.SOCK_STREAM)))
                except Exception: results.put((False,None))
            threading.Thread(target=resolve,daemon=True).start()
            ok,answers=results.get(timeout=max(.001,deadline-time.monotonic()))
            if not ok: raise OSError()
            ips=[a[4][0] for a in answers]
            if not ips or not all(public(ip) for ip in ips): raise IngestError(422,'URL is not allowed.')
            remaining=deadline-time.monotonic()
            if remaining<=0: raise TimeoutError()
            conn=None
            for ip in ips:
                remaining=deadline-time.monotonic()
                if remaining<=0: raise TimeoutError()
                try:
                    conn=factory(parsed.scheme,host,port,ip,remaining)
                    break
                except OSError: continue
            if conn is None: raise OSError()
            pinned_socket=getattr(conn,'sock',None)
            def expire(sock=pinned_socket):
                if sock:
                    try: sock.shutdown(socket.SHUT_RDWR)
                    except OSError: pass
                    sock.close()
            watchdog=threading.Timer(max(.001,deadline-time.monotonic()),expire)
            watchdog.daemon=True
            watchdog.start()
            try:
                path=parsed.path or '/'
                if parsed.query: path+='?'+parsed.query
                authority=('['+host+']') if ':' in host else host
                if parsed.port: authority+=':'+str(port)
                conn.request('GET',path,headers={'Host':authority,'Accept-Encoding':'identity','User-Agent':'TariffTrail/1.0'})
                if pinned_socket: pinned_socket.settimeout(max(.001,deadline-time.monotonic()))
                response=conn.getresponse()
                if response.status in (301,302,303,307,308):
                    location=response.getheader('Location')
                    if not location or hop==3: raise IngestError(422,'URL redirect limit exceeded.')
                    url=urljoin(url,location); continue
                if response.status!=200: raise IngestError(502,'Source fetch failed.')
                declared=response.getheader('Content-Type') or ''
                media=declared.split(';')[0].strip().lower()
                if media not in ALLOWED: raise IngestError(415,'Unsupported source type.')
                chunks=[]; size=0
                while True:
                    remaining=deadline-time.monotonic()
                    if remaining<=0: raise TimeoutError()
                    if getattr(conn,'sock',None): conn.sock.settimeout(remaining)
                    chunk=getattr(response,'read1',response.read)(min(65536,2*1024*1024+1-size))
                    if not chunk: break
                    size+=len(chunk)
                    if size>2*1024*1024: raise IngestError(413,'Fetched source exceeds the size limit.')
                    chunks.append(chunk)
                if time.monotonic()>deadline: raise TimeoutError()
                raw=b''.join(chunks)
                if media.startswith('image/') or media=='application/pdf':
                    from .sniff import sniff
                    if sniff(raw)!=media: raise IngestError(415,'Source type disagrees with its content.')
                if media in ('text/html','text/plain'):
                    from email.message import Message
                    header=Message(); header['content-type']=declared
                    charset=header.get_content_charset() or 'utf-8'
                    try: raw.decode(charset)
                    except (LookupError,UnicodeError): raise IngestError(415,'Source text encoding is unreadable.') from None
                    if charset.lower()!='utf-8': media=media+'; charset='+charset
                return raw,media,url
            finally:
                watchdog.cancel()
                conn.close()
    except IngestError: raise
    except (ValueError,UnicodeError): raise IngestError(422,'URL is not allowed.') from None
    except Exception: raise IngestError(502,'Source fetch failed or timed out.') from None
