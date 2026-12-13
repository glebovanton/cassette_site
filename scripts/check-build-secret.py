#!/usr/bin/env python3
"""Check configured credentials (and common encodings) without logging values."""
import base64
import os
from pathlib import Path
import sys
from urllib.parse import quote

if not os.environ.get('DATOCMS_API_TOKEN'):
    sys.exit('Missing DatoCMS token')
needles = {}
for key in ('DATOCMS_API_TOKEN', 'TELEGRAM_BOT_TOKEN', 'TELEGRAM_CHAT_ID'):
    value = os.environ.get(key, '')
    if not value:
        continue
    raw = value.encode()
    needles[key] = {raw, quote(value, safe='').encode(), base64.b64encode(raw), base64.urlsafe_b64encode(raw)}
roots = [Path('dist/spa'), Path('src/generated/cms.json')]
for root in roots:
    if not root.exists():
        sys.exit('Required scan input missing')
    for file in ([root] if root.is_file() else root.rglob('*')):
        if file.is_symlink():
            sys.exit('Symlink in scan input')
        if file.is_file():
            data = file.read_bytes()
            for key, encodings in needles.items():
                if any(secret in data for secret in encodings):
                    sys.exit(f'{key} credential found in generated output; deployment blocked')
print('BUILD SECRET SCAN: OK (DatoCMS and configured Telegram secrets)')
