"""Minimal in-memory fake of the Google Drive v3 REST endpoints the app uses (for local tests only)."""
import json, re, sys, time, uuid, threading
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from datetime import datetime, timezone, timedelta

FILES = {}          # id -> dict(meta) + 'content': bytes
LOCK = threading.Lock()
FAIL = {'mode': None, 'count': 0}
CALLS = []
TOKEN = 'test-token'

def iso(t): return datetime.fromtimestamp(t, timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z')

def matches(f, q):
    if not q: return True
    for m in re.finditer(r"name\s*=\s*'((?:[^'\\]|\\.)*)'", q):
        if f['name'] != m.group(1).replace("\\'", "'"): return False
    for m in re.finditer(r"name\s+contains\s+'((?:[^'\\]|\\.)*)'", q):
        if m.group(1) not in f['name']: return False
    for m in re.finditer(r"mimeType\s*=\s*'([^']*)'", q):
        if f['mimeType'] != m.group(1): return False
    for m in re.finditer(r"'([^']*)'\s+in\s+parents", q):
        if m.group(1) not in f.get('parents', []): return False
    if re.search(r"trashed\s*=\s*false", q) and f.get('trashed'): return False
    for m in re.finditer(r"appProperties\s+has\s+\{\s*key='([^']*)'\s+and\s+value='([^']*)'\s*\}", q):
        if (f.get('appProperties') or {}).get(m.group(1)) != m.group(2): return False
    for m in re.finditer(r"createdTime\s*<\s*'([^']*)'", q):
        if not f['createdTime'] < m.group(1): return False
    return True

def public(f, fields=None):
    out = {k: v for k, v in f.items() if k != 'content'}
    out['version'] = str(out['version'])
    out['size'] = str(len(f.get('content') or b''))
    return out

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def cors(self):
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET,POST,PATCH,DELETE,OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Authorization,Content-Type')
    def reply(self, code, obj=None, raw=None, ctype='application/json'):
        self.send_response(code); self.cors()
        body = raw if raw is not None else (json.dumps(obj).encode() if obj is not None else b'')
        if body or code != 204: self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body))); self.end_headers()
        if body: self.wfile.write(body)
    def do_OPTIONS(self): self.reply(204)
    def body(self):
        n = int(self.headers.get('Content-Length') or 0); return self.rfile.read(n) if n else b''
    def gate(self):
        u = urlparse(self.path)
        if u.path.startswith('/__'): return True
        CALLS.append((self.command, u.path, parse_qs(u.query).get('q', [''])[0][:80]))
        if FAIL['mode'] and FAIL['count'] != 0:
            FAIL['count'] -= 1
            if FAIL['mode'] == 'net': self.connection.close(); return False
            if FAIL['mode'] == 'auth': self.reply(401, {'error': {'message': 'Invalid Credentials'}}); return False
            if FAIL['mode'] == '500': self.reply(500, {'error': {'message': 'Backend Error'}}); return False
        if self.headers.get('Authorization') != 'Bearer ' + TOKEN:
            self.reply(401, {'error': {'message': 'Invalid Credentials'}}); return False
        return True

    def do_GET(self):
        if not self.gate(): return
        u = urlparse(self.path); qs = parse_qs(u.query)
        if u.path == '/__dump':
            with LOCK: return self.reply(200, [dict(public(f), contentLen=len(f.get('content') or b'')) for f in FILES.values()])
        if u.path == '/__calls': return self.reply(200, CALLS)
        if u.path == '/__content':
            f = FILES.get(qs['id'][0]); return self.reply(200, raw=f['content'], ctype='application/octet-stream')
        if u.path == '/drive/v3/files':
            q = qs.get('q', [''])[0]
            with LOCK: res = [public(f) for f in FILES.values() if matches(f, q)]
            return self.reply(200, {'files': res})
        m = re.match(r'^/drive/v3/files/([^/]+)$', u.path)
        if m:
            f = FILES.get(m.group(1))
            if not f: return self.reply(404, {'error': {'message': 'File not found'}})
            if qs.get('alt', [''])[0] == 'media': return self.reply(200, raw=f['content'] or b'', ctype=f['mimeType'])
            return self.reply(200, public(f))
        self.reply(404, {'error': {'message': 'no route'}})

    def do_POST(self):
        if not self.gate(): return
        u = urlparse(self.path); qs = parse_qs(u.query); data = self.body()
        if u.path == '/__reset':
            with LOCK: FILES.clear(); CALLS.clear(); FAIL.update(mode=None, count=0)
            return self.reply(200, {'ok': True})
        if u.path == '/__fail':
            FAIL.update(mode=qs.get('mode', [None])[0], count=int(qs.get('count', ['1'])[0])); return self.reply(200, FAIL)
        if u.path == '/__age':
            f = FILES[qs['id'][0]]; f['createdTime'] = iso(time.time() - float(qs['days'][0]) * 86400); return self.reply(200, public(f))
        if u.path == '/drive/v3/files':
            meta = json.loads(data or b'{}'); return self.reply(200, self.create(meta, b''))
        if u.path == '/upload/drive/v3/files' and qs.get('uploadType', [''])[0] == 'multipart':
            ct = self.headers.get('Content-Type', '')
            bnd = re.search(r'boundary=([^;]+)', ct).group(1).encode()
            parts = [p for p in data.split(b'--' + bnd) if p.strip() not in (b'', b'--')]
            def split(p):
                head, _, body = p.lstrip(b'\r\n').partition(b'\r\n\r\n')
                return head, body[:-2] if body.endswith(b'\r\n') else body
            mh, mb = split(parts[0]); ch, content = split(parts[1])
            meta = json.loads(mb)
            m2 = re.search(rb'Content-Type:\s*([^\r\n;]+)', ch)
            if m2 and not meta.get('mimeType'): meta['mimeType'] = m2.group(1).decode().strip()
            return self.reply(200, self.create(meta, content))
        self.reply(404, {'error': {'message': 'no route'}})

    def create(self, meta, content):
        fid = uuid.uuid4().hex[:16]
        f = {'id': fid, 'name': meta.get('name', 'untitled'), 'mimeType': meta.get('mimeType', 'application/octet-stream'),
             'parents': meta.get('parents', []), 'appProperties': meta.get('appProperties') or {}, 'trashed': False,
             'createdTime': iso(time.time()), 'version': 1, 'content': content}
        with LOCK: FILES[fid] = f
        return {'id': fid, 'version': '1'}

    def do_PATCH(self):
        if not self.gate(): return
        u = urlparse(self.path); data = self.body()
        m = re.match(r'^/upload/drive/v3/files/([^/]+)$', u.path)
        if not m: return self.reply(404, {'error': {'message': 'no route'}})
        f = FILES.get(m.group(1))
        if not f: return self.reply(404, {'error': {'message': 'File not found'}})
        with LOCK: f['content'] = data; f['version'] += 1
        self.reply(200, {'id': f['id'], 'version': str(f['version'])})

    def do_DELETE(self):
        if not self.gate(): return
        m = re.match(r'^/drive/v3/files/([^/]+)$', urlparse(self.path).path)
        with LOCK: ok = m and FILES.pop(m.group(1), None)
        self.reply(204 if ok else 404)

if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8780
    ThreadingHTTPServer(('127.0.0.1', port), H).serve_forever()
