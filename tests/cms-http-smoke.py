#!/usr/bin/env python3
"""Exercise the real PHP endpoint over HTTP, using only private local fixtures."""
import hashlib
import json
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
TOKEN = 'not-a-real-cms-token'
QUERY = 'fixture-query'
DATA = {key: [{'id': key}] for key in ('allServices', 'allStudents', 'allTeachers', 'allFeedbacks', 'allPrices')}


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        public = root / 'public_html'
        public.mkdir()
        shutil.copyfile(ROOT / 'public/cms.php', public / 'cms.php')
        (public / 'cms-query.json').write_text(json.dumps({'query': QUERY}))
        config = root / 'cassette-cms-config.json'
        cache = root / 'cassette-cms-cache.json'
        lock = root / 'cassette-cms-refresh.lock'
        config.write_text(json.dumps({'query': QUERY, 'token': TOKEN}))
        entry = {'key': hashlib.sha256((QUERY + ':50').encode()).hexdigest(),
                 'fetchedAt': int(time.time()), 'data': DATA}
        cache.write_text(json.dumps(entry))
        lock.write_text(str(int(time.time())))
        for path in (config, cache, lock):
            path.chmod(0o600)
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        server = subprocess.Popen(['php', '-S', f'127.0.0.1:{port}', '-t', str(public)],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            def call(path='/cms.php', method='GET'):
                request = Request(f'http://127.0.0.1:{port}{path}', method=method)
                try:
                    response = urlopen(request, timeout=3)
                except HTTPError as exc:
                    response = exc
                with response:
                    raw = response.read()
                    assert TOKEN.encode() not in raw
                    return response.status, response.headers, raw

            for _ in range(50):
                try:
                    status, headers, raw = call()
                    break
                except URLError:
                    time.sleep(0.05)
            else:
                raise RuntimeError('PHP server failed to start')
            assert status == 200 and json.loads(raw) == DATA
            assert headers['X-CMS-Cache'] == 'hit'
            assert headers['Cache-Control'] == 'public, max-age=60'
            assert headers.get_content_type() == 'application/json'
            assert headers['X-Content-Type-Options'] == 'nosniff'
            assert call(method='POST')[0] == 405
            assert call('/cms.php?query=arbitrary')[0] == 400
            assert call('/cassette-cms-config.json')[0] == 404
            assert call('/cassette-cms-cache.json')[0] == 404
            assert call('/cassette-cms-refresh.lock')[0] == 404
            entry['fetchedAt'] -= 301
            cache.write_text(json.dumps(entry))
            status, headers, raw = call()
            assert status == 200 and json.loads(raw) == DATA
            assert headers['X-CMS-Cache'] == 'stale'
            assert headers['Cache-Control'] == 'public, max-age=10'
            cache.unlink()
            status, headers, raw = call()
            assert status == 503 and json.loads(raw) == {'error': 'cms_unavailable'}
            assert headers['Cache-Control'] == 'no-store'
            config.unlink()
            assert call()[0] == 503
            print('CMS HTTP SMOKE: OK (hit, stale, errors, methods, public query, private files)')
        finally:
            server.terminate()
            server.wait(timeout=5)


if __name__ == '__main__':
    main()
