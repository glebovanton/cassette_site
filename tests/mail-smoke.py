#!/usr/bin/env python3
"""Local integration test. Never sends real email or reads production configuration."""
import json
import os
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
    token = '123456789:TEST_TOKEN_NOT_REAL_1234567890'
    chat_id = '-1001234567890'
    telegram_mode = root / 'telegram-mode'
    telegram_capture = root / 'telegram-capture'
    telegram_capture.mkdir()
    mail_mode = root / 'mail-mode'
    env = dict(os.environ, TELEGRAM_TEST_TOKEN=token, TELEGRAM_TEST_CHAT=chat_id,
               TELEGRAM_TEST_MODE=str(telegram_mode), TELEGRAM_TEST_CAPTURE=str(telegram_capture),
               MAIL_TEST_MODE=str(mail_mode))
    base = {'from': 'sender@example.com', 'to': ['receiver@example.com'], 'origins': [origin]}
    telegram = {'TELEGRAM_ENABLED': True, 'TELEGRAM_BOT_TOKEN': token, 'TELEGRAM_CHAT_ID': chat_id}

    def write_config(values):
        # JSON encoding avoids interpolating executable PHP or unescaped test values.
        import base64
        encoded = base64.b64encode(json.dumps(values).encode()).decode()
        config.write_text("<?php return json_decode(base64_decode('" + encoded + "'), true);")

    write_config({**base, **telegram})
    capture = root / 'mail-capture.txt'
    fake = root / 'fake-sendmail'
    mail_script = '#!/bin/sh\ncat >> "' + str(capture) + '"\nprintf "\\n--MAIL-END--\\n" >> "' + str(capture) + '"\nexit 0\n'
    fake.write_text(mail_script)
    fake.chmod(0o700)
    with (root / 'server.log').open('wb') as log:
        proc = subprocess.Popen(['php', '-d', f'sendmail_path={fake}',
                                     '-d', f'auto_prepend_file={ROOT / "tests/telegram-curl-stub.php"}',
                                     '-S', f'127.0.0.1:{port}', '-t', str(public)],
                                    env=env, stdout=log, stderr=log)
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
                if status in (200, 503):
                    assert result == {'ok': status == 200, 'code': 'accepted' if status == 200 else 'mail_unavailable'}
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
            assert not list(telegram_capture.iterdir()), 'Invalid requests triggered Telegram'
            # Keep the original email-only regression tests (legacy config has no flag).
            write_config(base)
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
            assert not list(telegram_capture.iterdir()), 'Disabled Telegram was contacted'
            fake.write_text(mail_script)

            def counts():
                return (capture.read_text().count('--MAIL-END--') if capture.exists() else 0,
                        len(list(telegram_capture.iterdir())))

            def reset_limiter():
                (root / 'cassette-mail-rate-limit.json').unlink(missing_ok=True)

            def case(label, status, mail_count, telegram_count, values=None, mode='ok',
                     mail_ok=True, mail_exception=False, data=None, headers=None, raw=None):
                reset_limiter()
                write_config({**base, **telegram} if values is None else values)
                telegram_mode.write_text(mode)
                mail_mode.write_text('exception' if mail_exception else 'ok')
                # Record mail attempts even when the transport returns failure.
                fake.write_text(mail_script if mail_ok else mail_script.replace('exit 0', 'exit 1'))
                before = counts()
                expect(label, status, data=good if data is None and raw is None else data,
                       headers=headers, raw=raw)
                assert counts() == (before[0]+mail_count, before[1]+telegram_count), label

            private_data = dict(good, name='Synthetic-customer-name',
                                message='Synthetic-customer-message <b>&</b> https://example.invalid/a')
            case('Both channels / Belarusian form', 200, 1, 1, data=private_data,
                 headers={'Origin': origin, 'Referer': origin + '/?contact=1'})
            messages = [json.loads(p.read_text()) for p in telegram_capture.iterdir()]
            assert messages[0]['text'] == ('Новая заявка с Cassette.by\n\nPhone: ' + private_data['phone'] +
                                           '\nName: ' + private_data['name'] + '\n\n' + private_data['message'])
            case('Both channels / Russian form', 200, 1, 1, data={'phone': '1234567'},
                 headers={'Origin': origin, 'Referer': origin + '/ru/?contact=1'})
            case('Legacy phone / both channels', 200, 1, 1, data={'email': good['phone']})
            longest = dict(good, name='Я' * 120, message='🎵' * 3000)
            case('Maximum Unicode form / both channels', 200, 1, 1, data=longest)
            messages = [json.loads(p.read_text()) for p in telegram_capture.iterdir()]
            assert any(m['text'].endswith(longest['message']) and len(m['text']) < 4096 for m in messages)
            case('Email failure does not block Telegram', 200, 1, 1, mail_ok=False)
            case('Email exception does not block Telegram', 200, 0, 1, mail_exception=True, data=private_data)
            case('Invalid email config does not block Telegram', 200, 0, 1,
                 values={**base, **telegram, 'to': ['invalid']})
            for mode in ('http', 'api', 'timeout', 'invalid-json', 'exception', 'rate-limit', 'redirect'):
                case('Telegram ' + mode + ' does not block email', 200, 1, 1, mode=mode, data=private_data)
            for mode in ('no-curl', 'init-failure', 'options-failure'):
                case('Telegram ' + mode + ' does not block email', 200, 1, 0, mode=mode)
            for changed in ({'TELEGRAM_BOT_TOKEN': ''}, {'TELEGRAM_CHAT_ID': ''},
                            {'TELEGRAM_CHAT_ID': '123456789'}, {'TELEGRAM_CHAT_ID': '@public_channel'},
                            {'TELEGRAM_CHAT_ID': '-0'}, {'TELEGRAM_BOT_TOKEN': 'bad/token'}):
                case('Invalid Telegram config does not block email', 200, 1, 0,
                     values={**base, **telegram, **changed})
            case('Both channels fail', 503, 1, 1, mode='api', mail_ok=False)
            case('Both channels throw', 503, 0, 1, mode='exception', mail_exception=True, data=private_data)
            case('Explicit kill switch', 200, 1, 0, values={**base, **telegram, 'TELEGRAM_ENABLED': False})
            case('Non-boolean flag stays disabled', 200, 1, 0, values={**base, **telegram, 'TELEGRAM_ENABLED': 'false'})
            case('Disabled Telegram + mail failure', 503, 1, 0,
                 values={**base, **telegram, 'TELEGRAM_ENABLED': False}, mail_ok=False)
            case('Enabled / rejected origin', 403, 0, 0, headers={'Origin': 'https://evil.example'})
            case('Enabled / malformed UTF-8', 422, 0, 0, raw=b'phone=1234567&message=%FF')
            case('Enabled / missing phone', 422, 0, 0, data={'name': 'Only name'})
            # The limiter is shared, so two attempted channels consume one slot.
            for _ in range(5):
                expect('Both channels count as one request', 200, data=good)
            before = counts()
            expect('Shared per-IP limit / both channels', 429, data=good)
            assert counts() == before
            reset_limiter()
            limiter = root / 'cassette-mail-rate-limit.json'
            limiter.write_text(json.dumps({'start': int(time.time()), 'total': 60, 'ips': {}}))
            expect('Shared global limit / both channels', 429, data=good)
            assert counts() == before
            limiter.write_text('invalid')
            expect('Corrupt limiter fails closed', 503, data=good)
            assert counts() == before
            logs = (root / 'server.log').read_text()
            for value in (token, chat_id, private_data['name'], private_data['message'], good['phone'],
                          'Synthetic transport exception', 'Synthetic mail exception'):
                assert value not in logs, 'Sensitive data reached the PHP log'
            assert 'Cassette forms: mail transport failed' in logs
            assert 'Cassette forms: telegram transport failed' in logs
            print('ALL FORM DELIVERY SMOKE TESTS: OK (fake mail and Telegram only)')
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
