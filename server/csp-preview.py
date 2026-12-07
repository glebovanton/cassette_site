import os
import json
import hashlib
import base64
from pathlib import Path
from html.parser import HTMLParser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

class Scripts(HTMLParser):
    def __init__(self):
        super().__init__()
        self.active = False
        self.hashes = []

    def handle_starttag(self, tag, attrs):
        if tag == 'script':
            self.active = 'src' not in dict(attrs)

    def handle_endtag(self, tag):
        if tag == 'script':
            self.active = False

    def handle_data(self, data):
        if self.active:
            digest = hashlib.sha256(data.encode()).digest()
            value = base64.b64encode(digest).decode()
            self.hashes.append("'sha256-" + value + "'")

parser = Scripts()
parser.feed(Path('dist/spa/index.html').read_text())

hashes = ' '.join(sorted(set(parser.hashes)))

policy = '; '.join([
    "default-src 'self'",
    "script-src 'self' https://client.crisp.chat https://connect.facebook.net " + hashes,
    "style-src 'self' 'unsafe-inline' https://client.crisp.chat",
    "img-src 'self' data: blob: https://*.crisp.chat https://www.datocms-assets.com https://www.facebook.com",
    "font-src 'self' data: https://client.crisp.chat",
    "media-src 'self' blob: https://*.crisp.chat https://www.datocms-assets.com",
    "connect-src 'self' https://*.crisp.chat wss://client.relay.crisp.chat wss://client.relay.rescue.crisp.chat https://www.facebook.com https://connect.facebook.net https://www.datocms-assets.com",
    "worker-src 'self' blob: https://client.crisp.chat",
    "frame-src 'self' https://assets.crisp.chat https://www.facebook.com",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self' https://www.facebook.com/tr https://www.facebook.com/tr/",
    "frame-ancestors 'self'"
])

Path('server/csp-preview-policy.txt').write_text(policy + '\n')

SPA_DIR = Path('dist/spa').resolve(strict=True)

class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(SPA_DIR), **kwargs)

    def log_message(self, *args):
        pass

    def end_headers(self):
        self.send_header(
            'Content-Security-Policy-Report-Only',
            policy + '; report-uri /__csp-report'
        )
        self.send_header('X-Content-Type-Options', 'nosniff')
        super().end_headers()

    def send_head(self):
        file = Path(self.translate_path(self.path))
        if file.suffix.lower() == '.php' or file.name.startswith('.'):
            self.send_error(403)
            return None
        return super().send_head()

    def list_directory(self, path):
        self.send_error(403)
        return None

    def do_POST(self):
        if self.path != '/__csp-report':
            self.send_error(405)
            return

        try:
            size = int(self.headers.get('Content-Length', 0))
            if not 0 < size <= 65536:
                self.send_error(413)
                return

            report = json.loads(self.rfile.read(size))
            report = report.get('csp-report', {})
            directive = report.get('effective-directive', '')
            blocked = report.get('blocked-uri', '')
            url = urlsplit(blocked)

            origin = url.hostname or url.scheme or blocked
            if blocked not in ['inline', 'eval']:
                origin = url.hostname or url.scheme or 'other'

            print('CSP:', directive, '|', origin, flush=True)
        except Exception:
            pass

        self.send_response(204)
        self.end_headers()

print('INLINE SCRIPT HASHES:', len(parser.hashes))
print('CSP PREVIEW: http://127.0.0.1:4175')

ThreadingHTTPServer(('127.0.0.1', 4175), Handler).serve_forever()
