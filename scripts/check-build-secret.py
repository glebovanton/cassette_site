#!/usr/bin/env python3
"""Check exact DatoCMS token (and common encodings) without logging values."""
import base64
import os
from pathlib import Path
import sys
from urllib.parse import quote

value = os.environ.get('DATOCMS_API_TOKEN', '')
if not value:
    sys.exit('Missing DatoCMS token')
raw = value.encode()
needles = {raw, quote(value, safe='').encode(), base64.b64encode(raw), base64.urlsafe_b64encode(raw)}
roots = [Path('dist/spa'), Path('src/generated/cms.json')]
for root in roots:
    if not root.exists():
        sys.exit('Required scan input missing')
    for file in ([root] if root.is_file() else root.rglob('*')):
        if file.is_symlink():
            sys.exit('Symlink in scan input')
        if file.is_file():
            data = file.read_bytes()
            if any(secret in data for secret in needles):
                sys.exit('DatoCMS credential found in generated output; deployment blocked')
print('DATOCMS SECRET SCAN: OK')
