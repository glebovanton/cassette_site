#!/usr/bin/env python3
"""Cassette production deploy. Only manifest-owned retired assets are pruned."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import secrets
import socket
import ssl
import stat
import sys
import tempfile
import time
from ftplib import FTP_TLS, error_perm, all_errors
from urllib.error import HTTPError
from urllib.request import Request, urlopen

CONFIG = 'cassette-mail-config.php'
CMS_CONFIG = 'cassette-cms-config.json'
ASSET_STATE = 'cassette-asset-state.json'
CMS_QUERY_FILE = 'cms-query.json'
ASSET_GRACE_SECONDS = 7 * 24 * 60 * 60
ASSET_STATE_MAX_BYTES = 4 * 1024 * 1024
ASSET_PATTERN = re.compile(
    r'assets/[A-Za-z0-9_][A-Za-z0-9_.-]*-[A-Za-z0-9_-]{8}'
    r'\.(?:js|css|woff2?|ttf|otf|eot|svg|png|jpe?g|webp|avif|gif|ico|mp4|webm|ogv|mp3|ogg|wav)'
)
ENTRY_SUFFIXES = {'.html', '.htm', '.js', '.mjs', '.css', '.php', '.json', '.xml', '.svg', '.txt', '.webmanifest'}
CMS_PRIVATE = {CMS_CONFIG, 'cassette-cms-cache.json', 'cassette-cms-refresh.lock'}
CMS_COLLECTIONS = ('allServices', 'allStudents', 'allTeachers', 'allFeedbacks', 'allPrices')

# s2 is retained as an explicit rollback profile. s9's FTP root is the document
# root; private PHP configuration is installed/managed by the hosting provider.
PROFILES = {
    's2': {
        'name': 's2',
        'host': 's2.open.by',
        'public_dir': '/public_html',
        'private_configs_via_ftp': True,
    },
    's9': {
        'name': 's9',
        'host': 's9.domain.by',
        'public_dir': '/',
        'private_configs_via_ftp': False,
    },
}
DEFAULT_PROFILE = PROFILES['s2']
# Backwards-compatible constants used by the offline asset-cleanup tests.
HOST = DEFAULT_PROFILE['host']
PUBLIC = DEFAULT_PROFILE['public_dir']

# The same manifest drives Vue routes, the static generator and FTPS.
SITE = json.loads((Path(__file__).resolve().parents[1] / 'src/site/pages.json').read_text(encoding='utf-8'))
ROUTE_ENTRIES = tuple(
    '/'.join(filter(None, (locale['prefix'].strip('/'), page['slug'], 'index.html')))
    for page in SITE['pages'].values() for locale in SITE['locales'].values()
    if locale['prefix'] or page['slug']
)
SEO_FILES = ('robots.txt', 'sitemap.xml', 'llms.txt', '.well-known/ard.json')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def ftp_join(directory, relative):
    relative = str(relative).lstrip('/')
    if directory == '/':
        return '/' + relative
    return directory.rstrip('/') + '/' + relative


def public_path(relative, profile=DEFAULT_PROFILE):
    return ftp_join(profile['public_dir'], relative)


def public_relative(ftp_path, profile):
    root = profile['public_dir']
    if root == '/':
        require(ftp_path.startswith('/'), 'FTP path is not absolute')
        return ftp_path.lstrip('/')
    prefix = root.rstrip('/') + '/'
    require(ftp_path.startswith(prefix), 'FTP path is outside the public directory')
    return ftp_path[len(prefix):]


def resolve_profile():
    name = os.environ.get('FTP_PROFILE', 's2').strip().lower()
    require(name in PROFILES, 'Unknown FTP profile')
    profile = PROFILES[name]
    require(os.environ.get('FTP_HOST', '') == profile['host'], 'Unexpected FTP host')
    ftp_dir = os.environ.get('FTP_DIR', '')
    if ftp_dir != '/':
        ftp_dir = ftp_dir.rstrip('/')
    require(ftp_dir == profile['public_dir'], 'Unexpected FTP directory')

    if name == 's9':
        expected_ip = os.environ.get('FTP_TEST_IP', '').strip()
        require(bool(expected_ip), 'Missing FTP_TEST_IP for s9 HTTP checks')
        try:
            resolved = {item[4][0] for host in ('cassette.by', 'www.cassette.by')
                        for item in socket.getaddrinfo(host, 443, family=socket.AF_INET, type=socket.SOCK_STREAM)}
        except OSError as exc:
            raise ValueError('Cannot resolve cassette.by for s9 checks') from exc
        require(resolved == {expected_ip}, 'cassette.by/www.cassette.by do not resolve exclusively to the configured s9 test IP')
    return profile


def inventory(root):
    require(root.is_dir() and not root.is_symlink(), 'Build directory missing or symlinked')
    files = []
    for path in sorted(root.rglob('*')):
        rel = path.relative_to(root).as_posix()
        require(not path.is_symlink(), 'Symlink in build')
        require(not any(ord(c) < 32 or ord(c) == 127 for c in rel), 'Unsafe build filename')
        if rel == '.htaccess':
            continue  # Keep live hosting/Passenger configuration unchanged.
        allowed_discovery_path = (rel == '.well-known' and path.is_dir()) or rel == '.well-known/ard.json'
        require(allowed_discovery_path or not any(part.startswith('.') for part in PurePosixPath(rel).parts), 'Unexpected hidden build path')
        require(PurePosixPath(rel).parts[0] not in {'scripts', 'server', 'tests', 'src', 'node_modules'}, 'Unexpected source directory in build')
        require(path.name.lower() not in ({CONFIG, ASSET_STATE, 'cassette-mail-rate-limit.json', 'cms.json', 'package.json', 'package-lock.json'} | CMS_PRIVATE)
                and not path.name.lower().startswith('cassette-cms-temp-'), 'Private or source file in build')
        if path.is_dir():
            continue
        require(path.is_file(), 'Nonregular file in build')
        require(path.suffix.lower() not in {'.php', '.phtml', '.phar', '.php3', '.php4', '.php5', '.php7', '.php8', '.inc'} or rel in {'sendmail.php', 'cms.php'}, 'Unexpected executable in build')
        if path.suffix.lower() == '.map':
            continue  # Never publish source maps in this workflow.
        files.append(rel)
    required = {'index.html', 'sendmail.php', 'cms.php', CMS_QUERY_FILE, *ROUTE_ENTRIES, *SEO_FILES}
    require(required.issubset(files), 'Required build files missing')
    return sorted(files, key=lambda x: (2 if x == 'index.html' else 1 if x in {'sendmail.php', 'cms.php'} else 0, x))


def remote_digest(ftp, path):
    digest = hashlib.sha256()
    ftp.retrbinary('RETR ' + path, digest.update)
    return digest.digest()


def check_file_mode(ftp, path, mode):
    expected = {'600': '-rw-------', '644': '-rw-r--r--'}.get(mode)
    require(expected is not None, 'Unsupported remote file mode')
    rows = []
    ftp.dir(path, rows.append)
    rows = [row for row in rows if row and not row.startswith('total ')]
    actual = rows[0].split()[0] if len(rows) == 1 else None
    require(actual == expected, f'Remote file is not a regular {mode} file')


def check_private_mode(ftp, path):
    check_file_mode(ftp, path, '600')


def check_public_file_blocked(relative):
    """A staging/state file must not be readable over HTTP on the s9 docroot."""
    url = 'https://cassette.by/' + relative.lstrip('/')
    request = Request(url, headers={'Cache-Control': 'no-cache', 'Pragma': 'no-cache'})
    try:
        with urlopen(request, timeout=15) as response:
            raise ValueError('Temporary/protected file is publicly readable')
    except HTTPError as exc:
        with exc:
            require(exc.code in {403, 404}, 'Temporary/protected file did not return HTTP 403/404')
    print(f'PUBLIC ACCESS BLOCK: OK (/{relative.lstrip("/")})', flush=True)


def check_state_visibility_probe(ftp, profile=DEFAULT_PROFILE):
    """On s9, prove a non-dotfile state manifest with mode 0600 is not web-readable."""
    if profile['private_configs_via_ftp']:
        return
    name = ASSET_STATE + '.probe-' + secrets.token_hex(16)
    path = '/' + name
    try:
        ftp.storbinary('STOR ' + path, io.BytesIO(b''))
        ftp.sendcmd('SITE CHMOD 600 ' + path)
        check_private_mode(ftp, path)
        ftp.storbinary('STOR ' + path, io.BytesIO(b'cassette asset-state visibility probe'))
        ftp.sendcmd('SITE CHMOD 600 ' + path)
        check_private_mode(ftp, path)
        check_public_file_blocked(name)
    finally:
        try:
            ftp.delete(path)
        except error_perm as exc:
            if not str(exc).startswith('550'):
                raise
    print('ASSET STATE HTTP PRIVACY: OK', flush=True)


def check_remote(ftp, profile=DEFAULT_PROFILE):
    ftp.cwd('/')
    names = {PurePosixPath(x.rstrip('/')).name for x in ftp.nlst()}
    if profile['private_configs_via_ftp']:
        require({'public_html', CONFIG}.issubset(names), 'FTP root does not match expected s2 account layout')
        check_private_mode(ftp, '/' + CONFIG)
        if CMS_CONFIG in names:
            check_private_mode(ftp, '/' + CMS_CONFIG)
        if ASSET_STATE in names:
            check_private_mode(ftp, '/' + ASSET_STATE)
        ftp.cwd(profile['public_dir'])
        public_names = {PurePosixPath(x.rstrip('/')).name for x in ftp.nlst()}
    else:
        public_names = names
        require({'index.html', 'sendmail.php', 'cms.php'}.issubset(public_names), 's9 FTP root does not match expected public document root')
        forbidden = {CONFIG, CMS_CONFIG, 'cassette-cms-cache.json', 'cassette-cms-refresh.lock', 'cassette-mail-rate-limit.json'}
        require(not (public_names & forbidden)
                and not any(name.startswith('cassette-cms-temp-') for name in public_names),
                'Private PHP files are visible in the s9 deployment root')
        if ASSET_STATE in public_names:
            check_private_mode(ftp, '/' + ASSET_STATE)
            check_public_file_blocked(ASSET_STATE)
    require({'index.html', 'sendmail.php', 'cms.php'}.issubset(public_names), 'Production entry files not found')
    ftp.cwd('/')


def ensure_parent(ftp, relative, profile=DEFAULT_PROFILE):
    parent = PurePosixPath(relative).parent
    ftp.cwd(profile['public_dir'])
    for part in parent.parts:
        if part in {'', '.', '/'}:
            continue
        try:
            ftp.cwd(part)
        except error_perm as exc:
            if not str(exc).startswith('550'):
                raise
            ftp.mkd(part)
            ftp.cwd(part)
    ftp.cwd('/')


def replace(ftp, destination, source, mode, profile=DEFAULT_PROFILE):
    """Upload privately, verify bytes, then atomically rename into place."""
    # s2's FTP root is private. On s9 the FTP root is public, so use a dotfile
    # in that root and prove HTTP cannot read it before moving it into place.
    # The preflight separately verifies cross-directory rename into assets and .well-known.
    stage_dir = '/'
    temporary = ftp_join(stage_dir, '.cassette-deploy-' + secrets.token_hex(16) + '.tmp')
    temporary_relative = public_relative(temporary, profile) if not profile['private_configs_via_ftp'] else None
    destination_relative = public_relative(destination, profile) if not profile['private_configs_via_ftp'] else None
    try:
        # Do not place payload in a newly created file until it is private.
        ftp.storbinary('STOR ' + temporary, io.BytesIO(b''))
        ftp.sendcmd('SITE CHMOD 600 ' + temporary)
        check_private_mode(ftp, temporary)
        digest = hashlib.sha256()
        with source.open('rb') as stream:
            ftp.storbinary('STOR ' + temporary, stream, callback=digest.update)
        ftp.sendcmd('SITE CHMOD ' + mode + ' ' + temporary)
        check_file_mode(ftp, temporary, mode)
        if temporary_relative is not None:
            # Even mode 0644 staging files must remain hidden by the web server.
            check_public_file_blocked(temporary_relative)
        require(remote_digest(ftp, temporary) == digest.digest(), 'Remote upload checksum mismatch')
        ftp.rename(temporary, destination)
        check_file_mode(ftp, destination, mode)
        if mode == '600' and destination_relative is not None:
            check_public_file_blocked(destination_relative)
    finally:
        # Never delete the destination. Only our unique temporary name.
        try:
            ftp.delete(temporary)
        except error_perm as exc:
            if not str(exc).startswith('550'):
                print('WARNING: temporary file cleanup failed', file=sys.stderr)
        except all_errors:
            print('WARNING: temporary file cleanup failed', file=sys.stderr)


def managed_asset(path):
    return isinstance(path, str) and ASSET_PATTERN.fullmatch(path) is not None


def reference_entry(path):
    """Non-hashed published text that may still reference an old build."""
    if not isinstance(path, str) or '\\' in path or any(ord(c) < 32 or ord(c) == 127 for c in path):
        return False
    p = PurePosixPath(path)
    return (not p.is_absolute() and p.as_posix() == path
            and all(not part.startswith('.') for part in p.parts)
            and p.suffix.lower() in ENTRY_SUFFIXES and not managed_asset(path))


def validate_asset_state(state):
    require(isinstance(state, dict) and set(state) == {'version', 'entries', 'assets'}
            and type(state['version']) is int and state['version'] == 1, 'Invalid asset state version')
    entries, assets = state['entries'], state['assets']
    require(isinstance(entries, list) and all(reference_entry(p) for p in entries)
            and len(entries) == len(set(entries)), 'Invalid asset state entries')
    require(isinstance(assets, dict), 'Invalid asset state assets')
    for path, record in assets.items():
        require(managed_asset(path) and isinstance(record, dict)
                and set(record) == {'sha256', 'retired_at'}, 'Invalid asset state path or record')
        digest, retired = record['sha256'], record['retired_at']
        require(isinstance(digest, str) and re.fullmatch(r'[0-9a-f]{64}', digest) is not None,
                'Invalid asset state checksum')
        require(retired is None or (type(retired) is int and retired >= 0), 'Invalid asset retirement date')


def load_asset_state(ftp, profile=DEFAULT_PROFILE):
    ftp.cwd('/')
    names = {PurePosixPath(x.rstrip('/')).name for x in ftp.nlst()}
    if ASSET_STATE not in names:
        return {'version': 1, 'entries': [], 'assets': {}}
    path = '/' + ASSET_STATE
    check_private_mode(ftp, path)
    if not profile['private_configs_via_ftp']:
        check_public_file_blocked(ASSET_STATE)
    raw = bytearray()

    def collect(chunk):
        require(len(raw) + len(chunk) <= ASSET_STATE_MAX_BYTES, 'Asset state too large')
        raw.extend(chunk)

    ftp.retrbinary('RETR ' + path, collect)
    state = json.loads(raw)
    validate_asset_state(state)
    return state


def save_asset_state(ftp, state, profile=DEFAULT_PROFILE):
    validate_asset_state(state)
    with tempfile.TemporaryDirectory(prefix='cassette-asset-state-') as directory:
        source = Path(directory) / ASSET_STATE
        source.write_text(json.dumps(state, sort_keys=True, separators=(',', ':')) + '\n', encoding='utf-8')
        require(source.stat().st_size <= ASSET_STATE_MAX_BYTES, 'Asset state too large')
        source.chmod(0o600)
        replace(ftp, '/' + ASSET_STATE, source, '600', profile)


def begin_asset_deploy(ftp, root, files, profile=DEFAULT_PROFILE):
    """Persist the union BEFORE publishing anything, including failed deploys."""
    state = load_asset_state(ftp, profile)
    current = {path for path in files if managed_asset(path)}
    entries = {path for path in files if reference_entry(path)}
    # Empty/unexpected builds must not retire every previous asset.
    require(bool(current) and 'index.html' in entries, 'Missing hashed build assets or entry')
    for path in current:
        with (root / path).open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        state['assets'][path] = {'sha256': digest, 'retired_at': None}
    state['entries'] = sorted(set(state['entries']) | entries)
    save_asset_state(ftp, state, profile)
    print(f'ASSET STATE: OK ({len(current)} current, {len(state["assets"])} tracked)', flush=True)
    return state, current, entries


def retained_entry(ftp, entries, profile=DEFAULT_PROFILE):
    """A removed source page remains live under this non-mirroring deploy."""
    for relative in entries:
        # Walk parent directories by listing, so removed directories are also
        # handled. Ambiguous FTP errors never count as proof of absence.
        ftp.cwd(profile['public_dir'])
        parts = PurePosixPath(relative).parts
        for i, part in enumerate(parts):
            names = {PurePosixPath(x.rstrip('/')).name for x in ftp.nlst()}
            if part not in names:
                break
            if i == len(parts) - 1:
                return relative
            ftp.cwd(part)
    return None


def finish_asset_deploy(ftp, state, current, entries, cleanup_enabled, profile=DEFAULT_PROFILE):
    """Retire only after HTTP checks; remove only known bytes past the grace period."""
    old_entry = retained_entry(ftp, sorted(set(state['entries']) - entries), profile)
    if old_entry:
        print(f'WARNING: ASSET CLEANUP PAUSED (old entry remains on hosting): {old_entry}', file=sys.stderr)
        return
    ftp.cwd('/')
    state['entries'] = sorted(entries)
    now = int(time.time())
    for path, record in state['assets'].items():
        if path not in current and record['retired_at'] is None:
            record['retired_at'] = now
    # Persist retirement times even when deletion is disabled.
    save_asset_state(ftp, state, profile)
    expired = [path for path, record in sorted(state['assets'].items())
               if path not in current and record['retired_at'] is not None
               and record['retired_at'] <= now - ASSET_GRACE_SECONDS]
    if not cleanup_enabled or not expired:
        print(f'ASSET CLEANUP: {"disabled" if not cleanup_enabled else "OK"} '
              f'({len(expired)} expired, 0 removed)', flush=True)
        return

    ftp.cwd(public_path('assets', profile))
    remote = {PurePosixPath(x.rstrip('/')).name for x in ftp.nlst()}
    ftp.cwd('/')
    removed = forgotten = 0
    for path in expired:
        if PurePosixPath(path).name not in remote:
            # A previous cleanup or manual removal may already have removed it.
            del state['assets'][path]
            forgotten += 1
            continue
        full = public_path(path, profile)
        rows = []
        ftp.dir(full, rows.append)
        rows = [row for row in rows if row and not row.startswith('total ')]
        if (len(rows) != 1 or not rows[0].startswith('-')
                or remote_digest(ftp, full).hex() != state['assets'][path]['sha256']):
            print(f'WARNING: ASSET CLEANUP SKIP (not a matching regular file): {path}', file=sys.stderr)
            continue
        ftp.delete(full)
        del state['assets'][path]
        removed += 1
        print(f'ASSET REMOVED: {path}', flush=True)
    if removed or forgotten:
        save_asset_state(ftp, state, profile)
    print(f'ASSET CLEANUP: OK ({removed} removed, {forgotten} already absent, '
          f'{len(expired) - removed - forgotten} protected)', flush=True)


def check_rename_probe(ftp, profile=DEFAULT_PROFILE):
    """Verify atomic cross-directory overwrite and, on s9, hidden staging."""
    token = secrets.token_hex(16)
    source = '/.cassette-deploy-source-' + token + '.tmp'
    source_relative = public_relative(source, profile) if not profile['private_configs_via_ftp'] else None
    payload = b'cassette-deploy-probe-v1'
    targets = [public_path(f'{directory}/.cassette-deploy-target-{token}.tmp', profile)
               for directory in ('assets', '.well-known')]
    try:
        for target in targets:
            target_relative = public_relative(target, profile) if not profile['private_configs_via_ftp'] else None
            ftp.storbinary('STOR ' + target, io.BytesIO(b'old'))
            ftp.sendcmd('SITE CHMOD 600 ' + target)
            check_private_mode(ftp, target)
            if target_relative is not None:
                check_public_file_blocked(target_relative)

            ftp.storbinary('STOR ' + source, io.BytesIO(b''))
            ftp.sendcmd('SITE CHMOD 600 ' + source)
            check_private_mode(ftp, source)
            ftp.storbinary('STOR ' + source, io.BytesIO(payload))
            ftp.sendcmd('SITE CHMOD 644 ' + source)
            check_file_mode(ftp, source, '644')
            if source_relative is not None:
                check_public_file_blocked(source_relative)
            require(remote_digest(ftp, source) == hashlib.sha256(payload).digest(), 'Rename probe source checksum mismatch')
            ftp.rename(source, target)
            require(remote_digest(ftp, target) == hashlib.sha256(payload).digest(), 'Atomic rename/overwrite probe mismatch')
            # The target is a disposable dotfile. Its pre-rename 0600 mode was
            # checked above; after rename it briefly has the public file mode.
            # Do not require dotfiles under .well-known to be blocked: that
            # directory is intentionally web-accessible for ARD discovery.
            ftp.delete(target)
    finally:
        try:
            ftp.delete(source)
        except error_perm as exc:
            if not str(exc).startswith('550'):
                raise
        for target in targets:
            try:
                ftp.delete(target)
            except error_perm as exc:
                if not str(exc).startswith('550'):
                    raise
    print('ATOMIC CROSS-DIRECTORY RENAME/OVERWRITE: OK', flush=True)


def check_public_cms():
    url = 'https://cassette.by/cms.php'
    request = Request(url, headers={'Accept': 'application/json', 'Cache-Control': 'no-cache'})
    with urlopen(request, timeout=15) as response:
        require(response.status == 200 and response.geturl() == url, 'CMS endpoint unavailable')
        require(response.headers.get('X-CMS-Cache') in {'hit', 'refresh', 'stale'}, 'CMS response missing cache status')
        require(response.headers.get_content_type() == 'application/json', 'CMS response is not JSON')
        raw = response.read(2 * 1024 * 1024 + 1)
    require(len(raw) <= 2 * 1024 * 1024, 'CMS response too large')
    data = json.loads(raw)
    require(isinstance(data, dict) and all(isinstance(data.get(key), list) for key in CMS_COLLECTIONS), 'CMS response invalid')
    print('PUBLIC CMS CHECK: OK', flush=True)


def check_public_query(source):
    url = 'https://cassette.by/' + CMS_QUERY_FILE
    expected = source.read_bytes()
    request = Request(url, headers={'Accept': 'application/json', 'Cache-Control': 'no-cache'})
    with urlopen(request, timeout=20) as response:
        require(response.status == 200 and response.geturl() == url, 'Public CMS query unavailable')
        require(response.headers.get_content_type() == 'application/json', 'Public CMS query is not JSON')
        require(response.read(len(expected) + 1) == expected, 'Public CMS query does not match uploaded build')
    print('PUBLIC CMS QUERY CHECK: OK', flush=True)


def check_public_route(relative, source):
    route = '/' + relative.removesuffix('index.html')
    expected = source.read_bytes()
    urls = {f'https://{host}{route}' for host in ('cassette.by', 'www.cassette.by')}
    for url in sorted(urls):
        request = Request(url, headers={'Accept': 'text/html', 'Accept-Encoding': 'identity', 'Cache-Control': 'no-cache'})
        with urlopen(request, timeout=20) as response:
            require(response.status == 200 and response.geturl() in urls, 'SPA route unavailable')
            require(response.headers.get_content_type() == 'text/html', 'SPA route is not HTML')
            require(response.read(len(expected) + 1) == expected, 'SPA route does not match uploaded build')
    print(f'PUBLIC ROUTE CHECK: OK ({route})', flush=True)


def check_public_seo(relative, source):
    expected = source.read_bytes()
    for host in ('cassette.by', 'www.cassette.by'):
        url = f'https://{host}/{relative}'
        urls = {f'https://{domain}/{relative}' for domain in ('cassette.by', 'www.cassette.by')}
        request = Request(url, headers={'Accept-Encoding': 'identity', 'Cache-Control': 'no-cache'})
        with urlopen(request, timeout=20) as response:
            require(response.status == 200 and response.geturl() in urls, 'SEO file unavailable')
            if relative in {'llms.txt', '.well-known/ard.json'}:
                expected_type = 'text/plain' if relative == 'llms.txt' else 'application/json'
                require(response.headers.get_content_type() == expected_type, 'Discovery file has incorrect content type')
            require(response.read(len(expected) + 1) == expected, 'SEO file does not match uploaded build')
    print(f'PUBLIC SEO CHECK: OK (/{relative})', flush=True)


def check_public_mail():
    url = 'https://cassette.by/sendmail.php'
    request = Request(url, headers={'Cache-Control': 'no-cache'})
    try:
        with urlopen(request, timeout=20):
            raise ValueError('Mail endpoint accepted GET')
    except HTTPError as exc:
        with exc:
            require(exc.code == 405 and exc.geturl() == url, 'Mail endpoint did not reject GET')
    print('PUBLIC MAIL GET CHECK: OK (405)', flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['validate', 'preflight', 'deploy'])
    parser.add_argument('--dist', type=Path, default=Path('dist/spa'))
    parser.add_argument('--config', type=Path)
    parser.add_argument('--cms-config', type=Path)
    args = parser.parse_args()
    stage = 'build inventory'
    ftp = None
    try:
        files = inventory(args.dist)
        print(f'BUILD INVENTORY: OK ({len(files)} public files; .htaccess and source maps not deployed)', flush=True)
        if args.mode == 'validate':
            return 0
        stage = 'FTPS profile and configuration'
        profile = resolve_profile()
        user = os.environ.get('FTP_USERNAME', '')
        password = os.environ.get('FTP_PASSWORD', '')
        require(bool(user and password), 'Missing FTP credentials')
        if args.mode == 'deploy' and profile['private_configs_via_ftp']:
            for config in (args.config, args.cms_config):
                require(config is not None and config.is_file() and not config.is_symlink(), 'Missing private config')
                require(not config.resolve().is_relative_to(args.dist.resolve()), 'Private config inside build')
                require(stat.S_IMODE(config.stat().st_mode) == 0o600, 'Local private config must have mode 0600')
            require(args.config.resolve() != args.cms_config.resolve(), 'Private configurations must be separate')
        elif args.config is not None or args.cms_config is not None:
            raise ValueError('s9 private configs are host-managed and must not be passed to deploy')
        if args.mode == 'deploy':
            cleanup = os.environ.get('FTP_ASSET_CLEANUP', 'true')
            require(cleanup in {'true', 'false'}, 'Invalid FTP_ASSET_CLEANUP')
        stage = 'FTPS connection and root checks'
        ftp = FTP_TLS(context=ssl.create_default_context(), timeout=60)
        stage = 'FTPS TCP connection and greeting'
        ftp.connect(profile['host'], 21)
        stage = 'FTPS TLS and authentication'
        ftp.login(user, password)
        stage = 'FTPS data channel protection'
        ftp.prot_p()
        stage = 'FTPS remote directory checks'
        check_remote(ftp, profile)
        print('FTPS ROOT CHECK: OK', flush=True)
        stage = 'atomic rename and staging privacy probe'
        check_rename_probe(ftp, profile)
        check_state_visibility_probe(ftp, profile)
        if args.mode == 'preflight':
            print('FTPS PREFLIGHT: OK', flush=True)
            return 0

        stage = 'private asset state'
        asset_state, current_assets, current_entries = begin_asset_deploy(ftp, args.dist, files, profile)
        critical = {'index.html', 'sendmail.php', 'cms.php', CMS_QUERY_FILE, *ROUTE_ENTRIES, *SEO_FILES}
        # Assets first, while old index and old handler are still live.
        for rel in files:
            if rel in critical:
                continue
            stage = 'public assets and pages'
            ensure_parent(ftp, rel, profile)
            replace(ftp, public_path(rel, profile), args.dist / rel, '644', profile)
        print('PUBLIC ASSETS AND PAGES: OK', flush=True)

        if profile['private_configs_via_ftp']:
            stage = 'private CMS configuration'
            replace(ftp, '/' + CMS_CONFIG, args.cms_config, '600', profile)

        # Query text is public, contains no credential, and is deployed with the
        # static build. The CMS token remains in the host-managed private file on s9.
        stage = 'public CMS query'
        replace(ftp, public_path(CMS_QUERY_FILE, profile), args.dist / CMS_QUERY_FILE, '644', profile)
        check_public_query(args.dist / CMS_QUERY_FILE)
        stage = 'CMS endpoint'
        replace(ftp, public_path('cms.php', profile), args.dist / 'cms.php', '644', profile)
        stage = 'public CMS check'
        check_public_cms()

        # Static route files depend on the new assets and CMS. Verify actual
        # direct GETs before switching the home page to History mode.
        for rel in ROUTE_ENTRIES:
            stage = 'SPA route upload ' + rel
            ensure_parent(ftp, rel, profile)
            replace(ftp, public_path(rel, profile), args.dist / rel, '644', profile)
            stage = 'public SPA route check ' + rel
            check_public_route(rel, args.dist / rel)

        # Publish sitemap and robots only after every public route is readable.
        for rel in SEO_FILES:
            stage = 'public SEO file ' + rel
            ensure_parent(ftp, rel, profile)
            replace(ftp, public_path(rel, profile), args.dist / rel, '644', profile)
            check_public_seo(rel, args.dist / rel)

        if profile['private_configs_via_ftp']:
            stage = 'private mail configuration'
            replace(ftp, '/' + CONFIG, args.config, '600', profile)
            print('PRIVATE CONFIG 0600: OK', flush=True)

        # The new PHP accepts the legacy phone field; index is published last.
        for rel in ('sendmail.php', 'index.html'):
            stage = rel
            replace(ftp, public_path(rel, profile), args.dist / rel, '644', profile)
            print(f'{rel}: OK', flush=True)
        stage = 'public home check'
        check_public_route('index.html', args.dist / 'index.html')
        stage = 'public mail GET check'
        check_public_mail()
        print('PUBLIC HTTP CHECK: OK', flush=True)
        print('DEPLOY: OK', flush=True)
        # Cleanup failure must not invalidate an already healthy production site.
        # The pre-publish union and retirement state remain conservative on failure.
        try:
            finish_asset_deploy(ftp, asset_state, current_assets, current_entries, cleanup == 'true', profile)
        except Exception as exc:
            print(f'WARNING: ASSET CLEANUP INCOMPLETE ({type(exc).__name__})', file=sys.stderr)
        return 0
    except Exception as exc:
        reason = getattr(exc, 'reason', exc)
        print('ERROR TYPE:', type(reason).__name__)
        print('ERRNO:', getattr(reason, 'errno', None))
        print('TLS VERIFY CODE:', getattr(reason, 'verify_code', None))
        print('HTTP STATUS:', getattr(exc, 'code', None))
        # Server replies and environment values are deliberately not logged.
        code = str(exc)[:3]
        code = ' FTP ' + code if code.isdigit() else ''
        print(f'DEPLOY FAILED at {stage}: {type(exc).__name__}{code}', file=sys.stderr)
        return 1
    finally:
        if ftp is not None:
            ftp.close()


if __name__ == '__main__':
    sys.exit(main())
