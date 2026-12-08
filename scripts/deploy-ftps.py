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
ASSET_STATE = 'cassette-asset-state.json'  # Private FTP root, not public_html.
ASSET_GRACE_SECONDS = 7 * 24 * 60 * 60
ASSET_STATE_MAX_BYTES = 4 * 1024 * 1024
ASSET_PATTERN = re.compile(
    r'assets/[A-Za-z0-9_][A-Za-z0-9_.-]*-[A-Za-z0-9_-]{8}'
    r'\.(?:js|css|woff2?|ttf|otf|eot|svg|png|jpe?g|webp|avif|gif|ico|mp4|webm|ogv|mp3|ogg|wav)'
)
ENTRY_SUFFIXES = {'.html', '.htm', '.js', '.mjs', '.css', '.php', '.json', '.xml', '.svg', '.txt', '.webmanifest'}
CMS_PRIVATE = {CMS_CONFIG, 'cassette-cms-cache.json', 'cassette-cms-refresh.lock'}
CMS_COLLECTIONS = ('allServices', 'allStudents', 'allTeachers', 'allFeedbacks', 'allPrices')
PUBLIC = '/public_html'
HOST = 's2.open.by'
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


def inventory(root):
    require(root.is_dir() and not root.is_symlink(), 'Build directory missing or symlinked')
    files = []
    for path in sorted(root.rglob('*')):
        rel = path.relative_to(root).as_posix()
        require(not path.is_symlink(), 'Symlink in build')
        require(not any(ord(c) < 32 or ord(c) == 127 for c in rel), 'Unsafe build filename')
        if rel == '.htaccess':
            continue  # Keep live Apache/Passenger configuration unchanged.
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
    require({'index.html', 'sendmail.php', 'cms.php', *ROUTE_ENTRIES, *SEO_FILES}.issubset(files), 'Required build files missing')
    return sorted(files, key=lambda x: (2 if x == 'index.html' else 1 if x in {'sendmail.php', 'cms.php'} else 0, x))


def remote_digest(ftp, path):
    digest = hashlib.sha256()
    ftp.retrbinary('RETR ' + path, digest.update)
    return digest.digest()


def check_private_mode(ftp, path):
    rows = []
    ftp.dir(path, rows.append)
    rows = [row for row in rows if row and not row.startswith('total ')]
    require(len(rows) == 1 and bool(re.match(r'^-rw-------\s', rows[0])), 'Remote private config is not a regular 0600 file')


def check_remote(ftp):
    ftp.cwd('/')
    names = {PurePosixPath(x.rstrip('/')).name for x in ftp.nlst()}
    require({'public_html', CONFIG}.issubset(names), 'FTP root does not match expected account layout')
    check_private_mode(ftp, '/' + CONFIG)
    ftp.cwd(PUBLIC)
    names = {PurePosixPath(x.rstrip('/')).name for x in ftp.nlst()}
    require({'index.html', 'sendmail.php'}.issubset(names), 'Production entry files not found')
    ftp.cwd('/')


def ensure_parent(ftp, relative):
    parent = PurePosixPath(relative).parent
    ftp.cwd(PUBLIC)
    for part in parent.parts:
        try:
            ftp.cwd(part)
        except error_perm as exc:
            if not str(exc).startswith('550'):
                raise
            ftp.mkd(part)
            ftp.cwd(part)
    ftp.cwd('/')


def replace(ftp, destination, source, mode):
    """Upload in private FTP root; verify bytes and mode before rename."""
    temporary = '/cassette-deploy-' + secrets.token_hex(16) + '.tmp'
    try:
        # Do not place payload in a newly created file until it is private.
        ftp.storbinary('STOR ' + temporary, io.BytesIO(b''))
        ftp.sendcmd('SITE CHMOD 600 ' + temporary)
        check_private_mode(ftp, temporary)
        digest = hashlib.sha256()
        with source.open('rb') as stream:
            ftp.storbinary('STOR ' + temporary, stream, callback=digest.update)
        ftp.sendcmd('SITE CHMOD ' + mode + ' ' + temporary)
        if mode == '600':
            check_private_mode(ftp, temporary)
        require(remote_digest(ftp, temporary) == digest.digest(), 'Remote upload checksum mismatch')
        ftp.rename(temporary, destination)
        if mode == '600':
            check_private_mode(ftp, destination)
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


def load_asset_state(ftp):
    ftp.cwd('/')
    names = {PurePosixPath(x.rstrip('/')).name for x in ftp.nlst()}
    if ASSET_STATE not in names:
        return {'version': 1, 'entries': [], 'assets': {}}
    path = '/' + ASSET_STATE
    check_private_mode(ftp, path)
    raw = bytearray()

    def collect(chunk):
        require(len(raw) + len(chunk) <= ASSET_STATE_MAX_BYTES, 'Asset state too large')
        raw.extend(chunk)

    ftp.retrbinary('RETR ' + path, collect)
    state = json.loads(raw)
    validate_asset_state(state)
    return state


def save_asset_state(ftp, state):
    validate_asset_state(state)
    with tempfile.TemporaryDirectory(prefix='cassette-asset-state-') as directory:
        source = Path(directory) / ASSET_STATE
        source.write_text(json.dumps(state, sort_keys=True, separators=(',', ':')) + '\n', encoding='utf-8')
        require(source.stat().st_size <= ASSET_STATE_MAX_BYTES, 'Asset state too large')
        source.chmod(0o600)
        replace(ftp, '/' + ASSET_STATE, source, '600')


def begin_asset_deploy(ftp, root, files):
    """Persist the union BEFORE publishing anything, including failed deploys."""
    state = load_asset_state(ftp)
    current = {path for path in files if managed_asset(path)}
    entries = {path for path in files if reference_entry(path)}
    # Empty/unexpected builds must not retire every previous asset.
    require(bool(current) and 'index.html' in entries, 'Missing hashed build assets or entry')
    for path in current:
        with (root / path).open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        state['assets'][path] = {'sha256': digest, 'retired_at': None}
    state['entries'] = sorted(set(state['entries']) | entries)
    save_asset_state(ftp, state)
    print(f'ASSET STATE: OK ({len(current)} current, {len(state["assets"])} tracked)', flush=True)
    return state, current, entries


def retained_entry(ftp, entries):
    """A removed source page remains live under this non-mirroring deploy."""
    for relative in entries:
        # Walk parent directories by listing, so removed directories are also
        # handled. Ambiguous FTP errors never count as proof of absence.
        ftp.cwd(PUBLIC)
        parts = PurePosixPath(relative).parts
        for i, part in enumerate(parts):
            names = {PurePosixPath(x.rstrip('/')).name for x in ftp.nlst()}
            if part not in names:
                break
            if i == len(parts) - 1:
                return relative
            ftp.cwd(part)
    return None


def finish_asset_deploy(ftp, state, current, entries, cleanup_enabled):
    """Retire only after HTTP checks; remove only known bytes past the grace period."""
    old_entry = retained_entry(ftp, sorted(set(state['entries']) - entries))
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
    save_asset_state(ftp, state)
    expired = [path for path, record in sorted(state['assets'].items())
               if path not in current and record['retired_at'] is not None
               and record['retired_at'] <= now - ASSET_GRACE_SECONDS]
    if not cleanup_enabled or not expired:
        print(f'ASSET CLEANUP: {"disabled" if not cleanup_enabled else "OK"} '
              f'({len(expired)} expired, 0 removed)', flush=True)
        return

    ftp.cwd(PUBLIC + '/assets')
    remote = {PurePosixPath(x.rstrip('/')).name for x in ftp.nlst()}
    ftp.cwd('/')
    removed = forgotten = 0
    for path in expired:
        if PurePosixPath(path).name not in remote:
            # A previous cleanup or manual removal may already have removed it.
            del state['assets'][path]
            forgotten += 1
            continue
        full = PUBLIC + '/' + path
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
        save_asset_state(ftp, state)
    print(f'ASSET CLEANUP: OK ({removed} removed, {forgotten} already absent, '
          f'{len(expired) - removed - forgotten} protected)', flush=True)


def check_cross_directory_rename(ftp):
    """Non-sensitive probe; deploy mode only. No existing files are touched."""
    name = 'cassette-deploy-probe-' + secrets.token_hex(16) + '.tmp'
    source, target = '/' + name, PUBLIC + '/' + name
    try:
        ftp.storbinary('STOR ' + source, io.BytesIO(b'probe'))
        ftp.rename(source, target)
        require(remote_digest(ftp, target) == hashlib.sha256(b'probe').digest(), 'Cross-directory probe mismatch')
    finally:
        for path in (source, target):
            try:
                ftp.delete(path)
            except error_perm as exc:
                if not str(exc).startswith('550'):
                    raise
    print('CROSS-DIRECTORY RENAME: OK', flush=True)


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
        stage = 'FTPS configuration'
        require(os.environ.get('FTP_HOST') == HOST, 'Unexpected FTP host')
        require(os.environ.get('FTP_DIR', '').rstrip('/') == PUBLIC, 'Unexpected FTP directory')
        user = os.environ.get('FTP_USERNAME', '')
        password = os.environ.get('FTP_PASSWORD', '')
        require(bool(user and password), 'Missing FTP credentials')
        if args.mode == 'deploy':
            cleanup = os.environ.get('FTP_ASSET_CLEANUP', 'true')
            require(cleanup in {'true', 'false'}, 'Invalid FTP_ASSET_CLEANUP')
            for config in (args.config, args.cms_config):
                require(config is not None and config.is_file() and not config.is_symlink(), 'Missing private config')
                require(not config.resolve().is_relative_to(args.dist.resolve()), 'Private config inside build')
                require(stat.S_IMODE(config.stat().st_mode) == 0o600, 'Local private config must have mode 0600')
            require(args.config.resolve() != args.cms_config.resolve(), 'Private configurations must be separate')
        stage = 'FTPS connection and root checks'
        ftp = FTP_TLS(context=ssl.create_default_context(), timeout=60)
        ftp.connect(HOST, 21)
        ftp.login(user, password)
        ftp.prot_p()
        check_remote(ftp)
        print('FTPS PREFLIGHT: OK', flush=True)
        if args.mode == 'preflight':
            return 0
        stage = 'cross-directory rename probe'
        check_cross_directory_rename(ftp)
        stage = 'private asset state'
        asset_state, current_assets, current_entries = begin_asset_deploy(ftp, args.dist, files)
        # Assets first, while old index and old handler are still live.
        for rel in files:
            if rel in {'index.html', 'sendmail.php', 'cms.php', *ROUTE_ENTRIES, *SEO_FILES}:
                continue
            stage = 'public assets and pages'
            ensure_parent(ftp, rel)
            replace(ftp, PUBLIC + '/' + rel, args.dist / rel, '644')
        print('PUBLIC ASSETS AND PAGES: OK', flush=True)
        # Publish and check the new CMS endpoint BEFORE touching the live entry point.
        stage = 'private CMS configuration'
        replace(ftp, '/' + CMS_CONFIG, args.cms_config, '600')
        stage = 'CMS endpoint'
        replace(ftp, PUBLIC + '/cms.php', args.dist / 'cms.php', '644')
        stage = 'public CMS check'
        check_public_cms()
        # Static route files depend on the new assets and CMS. Verify actual
        # direct GETs before switching the home page to History mode.
        for rel in ROUTE_ENTRIES:
            stage = 'SPA route upload ' + rel
            ensure_parent(ftp, rel)
            replace(ftp, PUBLIC + '/' + rel, args.dist / rel, '644')
            stage = 'public SPA route check ' + rel
            check_public_route(rel, args.dist / rel)
        # Publish sitemap and robots only after every public route is readable.
        for rel in SEO_FILES:
            stage = 'public SEO file ' + rel
            ensure_parent(ftp, rel)
            replace(ftp, PUBLIC + '/' + rel, args.dist / rel, '644')
            check_public_seo(rel, args.dist / rel)
        stage = 'private mail configuration'
        replace(ftp, '/' + CONFIG, args.config, '600')
        print('PRIVATE CONFIG 0600: OK', flush=True)
        # The new PHP accepts the legacy phone field; index is published last.
        for rel in ('sendmail.php', 'index.html'):
            stage = rel
            replace(ftp, PUBLIC + '/' + rel, args.dist / rel, '644')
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
            finish_asset_deploy(ftp, asset_state, current_assets, current_entries, cleanup == 'true')
        except Exception as exc:
            print(f'WARNING: ASSET CLEANUP INCOMPLETE ({type(exc).__name__})', file=sys.stderr)
        return 0
    except Exception as exc:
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
