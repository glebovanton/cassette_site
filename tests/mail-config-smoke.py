#!/usr/bin/env python3
"""Validate config generation and the public credential scan with fake secrets."""
import base64
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
TOKEN = '123456789:TEST_TOKEN_NOT_REAL_1234567890'
CHAT = '-1001234567890'
DATO = 'SYNTHETIC_DATO_TOKEN_NOT_REAL'
BASE = {k: v for k, v in os.environ.items() if not k.startswith(('MAIL_', 'TELEGRAM_', 'DATOCMS_'))}
BASE.update(MAIL_FROM='sender@example.invalid', MAIL_TO='one@example.invalid, two@example.invalid, one@example.invalid')

with tempfile.TemporaryDirectory(prefix='cassette-config-test-') as tmp:
    root = Path(tmp)
    config = root / 'cassette-mail-config.php'

    def generate(label, success=True, **env):
        before = config.read_bytes() if config.exists() else None
        result = subprocess.run(['php', str(ROOT / 'scripts/generate-mail-config.php'), str(config)],
                                env={**BASE, **env}, capture_output=True, text=True)
        assert (result.returncode == 0) == success, label
        for secret in (TOKEN, CHAT, BASE['MAIL_TO'], BASE['MAIL_FROM']):
            assert secret not in result.stdout + result.stderr, 'Credential in generator output'
        if success:
            assert stat.S_IMODE(config.stat().st_mode) == 0o600
            data = subprocess.check_output(['php', '-r', 'echo json_encode(require $argv[1]);', str(config)])
            values = json.loads(data)
            assert values['to'] == ['one@example.invalid', 'two@example.invalid']
            assert values['from'] == BASE['MAIL_FROM']
            assert values['origins'] == ['https://cassette.by', 'https://www.cassette.by']
        else:
            assert (config.read_bytes() if config.exists() else None) == before
            values = None
        print(label + ': OK')
        return values

    def disabled(values):
        assert values['TELEGRAM_ENABLED'] is False
        assert 'TELEGRAM_BOT_TOKEN' not in values and 'TELEGRAM_CHAT_ID' not in values

    disabled(generate('Legacy email-only config'))
    disabled(generate('Empty flag', TELEGRAM_ENABLED=''))
    enabled = {'TELEGRAM_ENABLED': 'true', 'TELEGRAM_BOT_TOKEN': TOKEN, 'TELEGRAM_CHAT_ID': CHAT}
    data = generate('Both channels / private config', **enabled)
    assert data['TELEGRAM_ENABLED'] is True and data['TELEGRAM_BOT_TOKEN'] == TOKEN and data['TELEGRAM_CHAT_ID'] == CHAT
    for label, overrides in (
        ('Missing token', {'TELEGRAM_BOT_TOKEN': ''}),
        ('Malformed token', {'TELEGRAM_BOT_TOKEN': 'bad/token'}),
        ('Missing chat ID', {'TELEGRAM_CHAT_ID': ''}),
        ('Private-user ID rejected', {'TELEGRAM_CHAT_ID': '1234567'}),
        ('Public username rejected', {'TELEGRAM_CHAT_ID': '@public'}),
        ('Invalid flag', {'TELEGRAM_ENABLED': '1'}),
        ('Invalid mail recipient', {'MAIL_TO': 'invalid'}),
        ('Header injection', {'MAIL_FROM': 'from@example.invalid\r\nBcc: other@example.invalid'}),
    ):
        generate(label, success=False, **{**enabled, **overrides})
    disabled(generate('Kill switch removes credentials', **{**enabled, 'TELEGRAM_ENABLED': 'false'}))
    assert not list(root.glob('.mail-config-*')), 'Temporary private config left behind'

    # The scanner checks exact and common encoded values without logging any.
    build = root / 'dist/spa'
    build.mkdir(parents=True)
    cms = root / 'src/generated/cms.json'
    cms.parent.mkdir(parents=True)
    cms.write_text('{}')
    asset = build / 'index.html'
    env = {**BASE, 'DATOCMS_API_TOKEN': DATO, **enabled}

    def scan(success, env=env):
        result = subprocess.run([sys.executable, str(ROOT / 'scripts/check-build-secret.py')],
                                cwd=root, env=env, capture_output=True, text=True)
        assert (result.returncode == 0) == success
        for secret in (TOKEN, CHAT, DATO):
            for encoding in (secret, quote(secret, safe=''), base64.b64encode(secret.encode()).decode()):
                assert encoding not in result.stdout + result.stderr, 'Credential in scanner output'

    asset.write_text('<html>clean</html>')
    scan(True)
    scan(True, {**BASE, 'DATOCMS_API_TOKEN': DATO})
    scan(False, BASE)
    for value in (TOKEN, CHAT, DATO):
        for encoded in (value, quote(value, safe=''), base64.b64encode(value.encode()).decode()):
            asset.write_text(encoded)
            scan(False)
    asset.write_text('clean')
    cms.write_text(json.dumps({'leak': TOKEN}))
    scan(False)
    print('BUILD CREDENTIAL SCAN: OK (plain, URL-encoded and base64 values; no logged secrets)')
