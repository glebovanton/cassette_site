#!/usr/bin/env python3
"""Local integration test. Never sends real email or reads production configuration."""
import json
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]

with tempfile.TemporaryDirectory(prefix='cassette-mail-test-') as tmp:
    root = Path(tmp)
    public = root / 'public'
    public.mkdir()
    shutil.copyfile(ROOT / 'public/sendmail.php', public / 'sendmail.php')
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    origin = f'http://127.0.0.1:{port}'
    url = origin + '/sendmail.php'
    config = root / 'cassette-mail-config.php'
    config.write_text("<?php return ['from'=>'sender@example.com','to'=>['receiver@example.com'],'origins'=>['" + origin + "']];")
    capture = root / 'mail-capture.txt'
    fake = root / 'fake-sendmail'
    fake.write_text('#!/bin/sh\ncat >> "' + str(capture) + '"\nprintf "\\n--MAIL-END--\\n" >> "' + str(capture) + '"\nexit 0\n')
    fake.chmod(0o700)
    with (root / 'server.log').open('wb') as log:
        proc = subprocess.Popen(['php', '-d', f'sendmail_path={fake}', '-S', f'127.0.0.1:{port}', '-t', str(public)], stdout=log, stderr=log)
        try:
            for _ in range(60):
                try:
                    with socket.create_connection(('127.0.0.1', port), timeout=.2):
                        break
                except OSError:
                    time.sleep(.1)
            else:
                raise RuntimeError('Test server did not start')

            def request(data=None, headers=None, raw=None):
                body = raw if raw is not None else (urllib.parse.urlencode(data).encode() if data is not None else None)
                req = urllib.request.Request(url, data=body, headers=headers or {})
                try:
                    response = urllib.request.urlopen(req, timeout=5)
                except urllib.error.HTTPError as error:
                    response = error
                with response:
                    status = response.status
                    result = json.load(response)
                assert result['ok'] == (status == 200), result
                return status

            def expect(label, status, **kwargs):
                got = request(**kwargs)
                assert got == status, f'{label}: expected {status}, got {got}'
                print(f'{label}: OK ({got})')

            good = {'name': 'Тест & Example', 'phone': '+375 (29) 000-00-00', 'message': 'Example: A+B & C\nSecond line'}
            expect('GET blocked', 405)
            expect('Wrong content type', 415, raw=b'{}', headers={'Content-Type':'application/json'})
            expect('Oversized payload', 413, raw=b'x'*65537)
            expect('Missing fields', 422, data={'name':'Test'})
            expect('Array field', 422, data={'name[]':'Test','phone':good['phone'],'message':'Test'})
            expect('Header injection', 422, data=dict(good, name='Test\r\nBcc: other@example.com'))
            expect('Invalid phone', 422, data=dict(good, phone='not a contact'))
            expect('Empty phone', 422, data=dict(good, phone='  '))
            expect('Email is not a phone', 422, data=dict(good, phone='visitor@example.com'))
            expect('Phone array', 422, data={'phone[]':good['phone']})
            expect('Phone header injection', 422, data={'phone':good['phone']+'\r\nBcc: other@example.com'})
            expect('Too few digits', 422, data={'phone':'123456'})
            expect('Too many digits', 422, data={'phone':'1234567890123456'})
            expect('Invalid optional message array', 422, data={'phone':good['phone'],'message[]':'Test'})
            expect('Optional name too long', 422, data={'phone':good['phone'],'name':'x'*121})
            expect('Optional message too long', 422, data={'phone':good['phone'],'message':'x'*3001})
            expect('Legacy email value rejected', 422, data={'email':'visitor@example.com'})
            expect('Cross-site origin', 403, data=good, headers={'Origin':'https://example.net'})
            expect('Cross-site fetch metadata', 403, data=good, headers={'Sec-Fetch-Site':'cross-site'})
            config.rename(root / 'config-hidden.php')
            expect('Missing private config', 503, data=good)
            (root / 'config-hidden.php').rename(config)
            assert not capture.exists(), 'Invalid requests triggered mail'
            expect('Phone with optional fields', 200, data=good, headers={'Origin': origin})
            expect('Phone only, no optional fields', 200, data={'phone':good['phone']})
            expect('Phone with empty optional fields', 200, data={'phone':'1234567','name':'  ','message':''})
            expect('Legacy phone field', 200, data={'email':good['phone']})
            expect('Phone with optional name only', 200, data={'phone':good['phone'],'name':'Test','subject':'untrusted-subject'})
            content = capture.read_text()
            assert 'Reply-To:' not in content
            assert 'A+B & C' in content
            assert 'untrusted-subject' not in content
            assert 'Phone: +375 (29) 000-00-00' in content
            assert 'Phone: 1234567' in content
            print('Fixed headers and intact encoded payload: OK')
            expect('Rate limit', 429, data=good)
            assert capture.read_text().count('--MAIL-END--') == 5
            (root / 'cassette-mail-rate-limit.json').unlink()
            fake.write_text('#!/bin/sh\nexit 1\n')
            expect('Mail failure', 503, data=good)
            print('ALL MAIL SMOKE TESTS: OK (fake transport only)')
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
