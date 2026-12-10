#!/usr/bin/env python3
"""Offline tests: build inventory and simulated FTPS file replacement."""
from ftplib import error_perm
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import tempfile
import sys
import unittest
from unittest.mock import patch, MagicMock
from contextlib import ExitStack
from urllib.error import HTTPError

sys.dont_write_bytecode = True

spec = importlib.util.spec_from_file_location('deploy_ftps', Path(__file__).resolve().parents[1] / 'scripts/deploy-ftps.py')
d = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d)


class FakeFTP:
    def __init__(self, files=None):
        self.files = files if files is not None else {'/cassette-mail-config.php': (b'old', '600')}
        self.corrupt = False
        self.fail_chmod = False
        self.fail_rename = False
        self.directory = '/'
        self.deleted = []
        self.fail_delete = False

    def cwd(self, path):
        if not path.startswith('/'):
            path = self.directory.rstrip('/') + '/' + path
        self.directory = str(PurePosixPath(path))

    def nlst(self):
        prefix = self.directory.rstrip('/') + '/'
        return sorted({p[len(prefix):].split('/')[0] for p in self.files if p.startswith(prefix)})

    def storbinary(self, command, stream, callback=None):
        path = command.split(' ', 1)[1]
        content = stream.read()
        if callback:
            callback(content)
        mode = self.files.get(path, (None, '644'))[1]
        self.files[path] = (content + (b'bad' if self.corrupt and content else b''), mode)

    def sendcmd(self, command):
        _, _, mode, path = command.split(' ', 3)
        if self.fail_chmod:
            raise error_perm('550 denied')
        self.files[path] = (self.files[path][0], mode)

    def dir(self, path, callback):
        mode = self.files[path][1]
        callback(('lrwxrwxrwx' if mode == 'link' else '-rw-------' if mode == '600' else '-rw-r--r--') + ' 1 u g 0 Dec 8 00:00 ' + path)

    def retrbinary(self, command, callback):
        callback(self.files[command.split(' ', 1)[1]][0])

    def rename(self, old, new):
        if self.fail_rename:
            raise error_perm('550 denied')
        self.files[new] = self.files.pop(old)

    def delete(self, path):
        if path not in self.files:
            raise error_perm('550 absent')
        if self.fail_delete and path.startswith(d.PUBLIC + '/assets/'):
            raise error_perm('550 denied')
        del self.files[path]
        self.deleted.append(path)


class Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / 'index.html').write_text('index')
        (self.root / 'sendmail.php').write_text('<?php')
        (self.root / 'cms.php').write_text('<?php')
        for relative in d.ROUTE_ENTRIES:
            entry = self.root / relative
            entry.parent.mkdir(parents=True, exist_ok=True)
            entry.write_text('route')
        (self.root / d.CMS_QUERY_FILE).write_text('{\"query\":\"fixture\"}\n')
        for relative in d.SEO_FILES:
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('seo')

    def test_inventory_order(self):
        (self.root / 'assets').mkdir()
        (self.root / 'assets/app.js').write_text('js')
        (self.root / 'assets/app.js.map').write_text('map')
        (self.root / '.htaccess').write_text('keep remote')
        self.assertEqual(d.inventory(self.root), [*sorted(['assets/app.js', d.CMS_QUERY_FILE, *d.ROUTE_ENTRIES, *d.SEO_FILES]), 'cms.php', 'sendmail.php', 'index.html'])

    def test_inventory_rejects_private_and_unexpected_php(self):
        for name in ('cassette-mail-config.php', '.env', 'bad.php', 'cms.json', 'cassette-cms-config.json', 'cassette-cms-cache.json', 'cassette-cms-refresh.lock', 'cassette-cms-temp-123', d.ASSET_STATE):
            p = self.root / name
            p.write_text('x')
            with self.assertRaises(ValueError):
                d.inventory(self.root)
            p.unlink()

    def test_inventory_requires_cms_query(self):
        (self.root / d.CMS_QUERY_FILE).unlink()
        with self.assertRaises(ValueError):
            d.inventory(self.root)

    def test_inventory_requires_cms(self):
        (self.root / 'cms.php').unlink()
        with self.assertRaises(ValueError):
            d.inventory(self.root)

    def test_inventory_requires_routes(self):
        (self.root / d.ROUTE_ENTRIES[0]).unlink()
        with self.assertRaises(ValueError):
            d.inventory(self.root)

    def test_public_route_rejects_wrong_body(self):
        relative = d.ROUTE_ENTRIES[0]
        for body in (b'route', b'old root page'):
            response = MagicMock()
            response.__enter__.return_value = response
            response.status = 200
            response.geturl.return_value = 'https://cassette.by/' + relative.removesuffix('index.html')
            response.headers.get_content_type.return_value = 'text/html'
            response.read.return_value = body
            with patch.object(d, 'urlopen', return_value=response):
                if body == b'route':
                    d.check_public_route(relative, self.root / relative)
                else:
                    with self.assertRaises(ValueError):
                        d.check_public_route(relative, self.root / relative)

    def test_inventory_requires_seo(self):
        for relative in d.SEO_FILES:
            path = self.root / relative
            path.unlink()
            with self.assertRaises(ValueError):
                d.inventory(self.root)
            path.write_text('seo')

    def test_inventory_allows_only_public_ard_in_well_known(self):
        self.assertIn('.well-known/ard.json', d.inventory(self.root))
        forbidden = self.root / '.well-known' / 'private.json'
        forbidden.write_text('private')
        with self.assertRaises(ValueError):
            d.inventory(self.root)

    def test_public_seo_rejects_wrong_body(self):
        response = MagicMock()
        response.__enter__.return_value = response
        response.status = 200
        response.geturl.return_value = 'https://cassette.by/robots.txt'
        response.read.return_value = b'seo'
        with patch.object(d, 'urlopen', return_value=response):
            d.check_public_seo('robots.txt', self.root / 'robots.txt')
            response.read.return_value = b'<html>wrong</html>'
            with self.assertRaises(ValueError):
                d.check_public_seo('robots.txt', self.root / 'robots.txt')

    def test_discovery_content_type(self):
        response = MagicMock()
        response.__enter__.return_value = response
        response.status = 200
        response.read.return_value = b'seo'
        with patch.object(d, 'urlopen', return_value=response):
            for relative, content_type in (('llms.txt', 'text/plain'), ('.well-known/ard.json', 'application/json')):
                response.geturl.return_value = 'https://cassette.by/' + relative
                response.headers.get_content_type.return_value = content_type
                d.check_public_seo(relative, self.root / relative)
                response.headers.get_content_type.return_value = 'text/html'
                with self.assertRaises(ValueError):
                    d.check_public_seo(relative, self.root / relative)

    def test_inventory_rejects_symlink(self):
        (self.root / 'link').symlink_to(self.root / 'index.html')
        with self.assertRaises(ValueError):
            d.inventory(self.root)

    def test_replace(self):
        ftp = FakeFTP()
        d.replace(ftp, '/cassette-mail-config.php', self.root / 'index.html', '600')
        self.assertEqual(ftp.files, {'/cassette-mail-config.php': (b'index', '600')})

    def test_failure_preserves_config(self):
        for flag in ('corrupt', 'fail_chmod', 'fail_rename'):
            ftp = FakeFTP()
            setattr(ftp, flag, True)
            with self.assertRaises((ValueError, error_perm)):
                d.replace(ftp, '/cassette-mail-config.php', self.root / 'index.html', '600')
            self.assertEqual(ftp.files, {'/cassette-mail-config.php': (b'old', '600')})

    def test_validate_and_preflight_never_write_asset_state(self):
        with ExitStack() as stack:
            stack.enter_context(patch.dict(os.environ, {'FTP_PROFILE': 's2', 'FTP_HOST': d.HOST, 'FTP_DIR': d.PUBLIC,
                                                       'FTP_USERNAME': 'test', 'FTP_PASSWORD': 'test'}))
            ftp = stack.enter_context(patch.object(d, 'FTP_TLS', return_value=MagicMock()))
            stack.enter_context(patch.object(d, 'check_remote'))
            probe = stack.enter_context(patch.object(d, 'check_rename_probe'))
            begin = stack.enter_context(patch.object(d, 'begin_asset_deploy'))
            finish = stack.enter_context(patch.object(d, 'finish_asset_deploy'))
            replace = stack.enter_context(patch.object(d, 'replace'))
            for mode in ('validate', 'preflight'):
                with patch.object(sys, 'argv', ['deploy-ftps.py', mode, '--dist', str(self.root)]):
                    self.assertEqual(d.main(), 0)
            ftp.assert_called_once()
            probe.assert_called_once()
            begin.assert_not_called()
            finish.assert_not_called()
            replace.assert_not_called()

    def test_public_cms_query_exact_body_and_type(self):
        source = self.root / d.CMS_QUERY_FILE
        response = MagicMock()
        response.__enter__.return_value = response
        response.status = 200
        response.geturl.return_value = 'https://cassette.by/' + d.CMS_QUERY_FILE
        response.headers.get_content_type.return_value = 'application/json'
        response.read.return_value = source.read_bytes()
        with patch.object(d, 'urlopen', return_value=response):
            d.check_public_query(source)
            response.headers.get_content_type.return_value = 'text/html'
            with self.assertRaises(ValueError):
                d.check_public_query(source)
            response.headers.get_content_type.return_value = 'application/json'
            response.read.return_value = b'{}'
            with self.assertRaises(ValueError):
                d.check_public_query(source)

    def test_public_file_blocked_requires_403_or_404(self):
        url = 'https://cassette.by/.cassette-deploy-probe.tmp'
        for status in (403, 404):
            with patch.object(d, 'urlopen', side_effect=HTTPError(url, status, 'Blocked', {}, None)):
                d.check_public_file_blocked('.cassette-deploy-probe.tmp')
        for status in (200, 500):
            if status == 200:
                with patch.object(d, 'urlopen', return_value=MagicMock()):
                    with self.assertRaises(ValueError):
                        d.check_public_file_blocked('.cassette-deploy-probe.tmp')
            else:
                with patch.object(d, 'urlopen', side_effect=HTTPError(url, status, 'Unexpected', {}, None)):
                    with self.assertRaises(ValueError):
                        d.check_public_file_blocked('.cassette-deploy-probe.tmp')

    def test_public_mail_get(self):
        url = 'https://cassette.by/sendmail.php'
        with patch.object(d, 'urlopen', side_effect=HTTPError(url, 405, 'Method not allowed', {}, None)):
            d.check_public_mail()
        for status in (403, 404, 500):
            with patch.object(d, 'urlopen', side_effect=HTTPError(url, status, 'Unexpected', {}, None)):
                with self.assertRaises(ValueError):
                    d.check_public_mail()
        with patch.object(d, 'urlopen', return_value=MagicMock()):
            with self.assertRaises(ValueError):
                d.check_public_mail()

    def test_deploy_cms_before_index(self):
        scenarios = ('success', 'query', 'cms', 'route', 'home', 'mail', 'cleanup', 'state')
        for failure in scenarios:
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as private:
                cfg = Path(private) / 'mail.php'
                cms = Path(private) / 'cms.json'
                for path in (cfg, cms):
                    path.write_text('fixture')
                    path.chmod(0o600)
                events = []

                def replace(ftp, dest, source, mode, profile):
                    events.append((dest, mode))

                def begin(*args):
                    events.append(('state', None))
                    if failure == 'state':
                        raise ValueError('State unavailable')
                    return {}, set(), set()

                def probe():
                    events.append(('health', None))
                    if failure == 'cms':
                        raise ValueError('CMS offline')

                def route_probe(relative, source):
                    events.append(('route ' + relative, None))
                    if failure == ('home' if relative == 'index.html' else 'route'):
                        raise ValueError('Direct route unavailable')

                def mail_probe():
                    events.append(('mail', None))
                    if failure == 'mail':
                        raise ValueError('Mail GET not blocked')

                def finish(*args):
                    events.append(('cleanup', None))
                    if failure == 'cleanup':
                        raise error_perm('550 denied')

                with ExitStack() as stack:
                    stack.enter_context(patch.dict(os.environ, {'FTP_PROFILE': 's2', 'FTP_HOST': d.HOST, 'FTP_DIR': d.PUBLIC,
                                                               'FTP_USERNAME': 'test', 'FTP_PASSWORD': 'test',
                                                               'FTP_ASSET_CLEANUP': 'true'}))
                    stack.enter_context(patch.object(sys, 'argv', ['deploy-ftps.py', 'deploy', '--dist', str(self.root),
                                                                   '--config', str(cfg), '--cms-config', str(cms)]))
                    for name in ('check_remote', 'check_rename_probe', 'ensure_parent'):
                        stack.enter_context(patch.object(d, name))
                    stack.enter_context(patch.object(d, 'FTP_TLS', return_value=MagicMock()))
                    stack.enter_context(patch.object(d, 'replace', side_effect=replace))
                    stack.enter_context(patch.object(d, 'begin_asset_deploy', side_effect=begin))
                    stack.enter_context(patch.object(d, 'finish_asset_deploy', side_effect=finish))
                    def query_probe(source):
                        events.append(('query', None))
                        if failure == 'query':
                            raise ValueError('CMS query unavailable')
                    stack.enter_context(patch.object(d, 'check_public_query', side_effect=query_probe))
                    stack.enter_context(patch.object(d, 'check_public_cms', side_effect=probe))
                    stack.enter_context(patch.object(d, 'check_public_route', side_effect=route_probe))
                    stack.enter_context(patch.object(d, 'check_public_seo', side_effect=lambda rel, source: events.append(('seo ' + rel, None))))
                    stack.enter_context(patch.object(d, 'check_public_mail', side_effect=mail_probe))
                    result = d.main()
                expected = [('state', None)]
                if failure != 'state':
                    expected.extend([('/' + d.CMS_CONFIG, '600'), (d.PUBLIC + '/' + d.CMS_QUERY_FILE, '644'), ('query', None)])
                if failure not in ('state', 'query'):
                    expected.extend([(d.PUBLIC + '/cms.php', '644'), ('health', None)])
                if failure not in ('state', 'query', 'cms'):
                    for relative in d.ROUTE_ENTRIES:
                        expected.extend([(d.PUBLIC + '/' + relative, '644'), ('route ' + relative, None)])
                        if failure == 'route':
                            break
                if failure not in ('state', 'query', 'cms', 'route'):
                    for relative in d.SEO_FILES:
                        expected.extend([(d.PUBLIC + '/' + relative, '644'), ('seo ' + relative, None)])
                    expected.extend([('/' + d.CONFIG, '600'), (d.PUBLIC + '/sendmail.php', '644'),
                                     (d.PUBLIC + '/index.html', '644'), ('route index.html', None)])
                    if failure != 'home':
                        expected.append(('mail', None))
                        if failure != 'mail':
                            expected.append(('cleanup', None))
                self.assertEqual(result, 0 if failure in ('success', 'cleanup') else 1)
                self.assertEqual(events, expected)

    def test_cross_directory_probe(self):
        ftp = FakeFTP()
        d.check_rename_probe(ftp)
        self.assertEqual(ftp.files, {'/cassette-mail-config.php': (b'old', '600')})


    def test_s2_remote_root_allows_missing_cms_config_before_first_deploy(self):
        ftp = FakeFTP({'/public_html/index.html': (b'index', '644'),
                       '/public_html/sendmail.php': (b'php', '644'),
                       '/public_html/cms.php': (b'php', '644'),
                       '/cassette-mail-config.php': (b'private', '600'),
                       '/public_html': (b'', '755')})
        d.check_remote(ftp, d.PROFILES['s2'])

    def test_s9_preflight_runs_without_private_config_files(self):
        with tempfile.TemporaryDirectory() as temp:
            with ExitStack() as stack:
                stack.enter_context(patch.dict(os.environ, {'FTP_PROFILE': 's9', 'FTP_HOST': 's9.domain.by',
                    'FTP_DIR': '/', 'FTP_TEST_IP': '93.84.119.244', 'FTP_USERNAME': 'test', 'FTP_PASSWORD': 'test'}))
                stack.enter_context(patch.object(d.socket, 'getaddrinfo', return_value=[(None, None, None, None, ('93.84.119.244', 443))]))
                stack.enter_context(patch.object(sys, 'argv', ['deploy-ftps.py', 'preflight', '--dist', str(self.root)]))
                stack.enter_context(patch.object(d, 'FTP_TLS', return_value=MagicMock()))
                stack.enter_context(patch.object(d, 'check_remote'))
                probe = stack.enter_context(patch.object(d, 'check_rename_probe'))
                state_probe = stack.enter_context(patch.object(d, 'check_state_visibility_probe'))
                self.assertEqual(d.main(), 0)
                probe.assert_called_once()
                state_probe.assert_called_once()

    def test_s9_profile_resolution_requires_matching_host_root_and_ip(self):
        env = {'FTP_PROFILE': 's9', 'FTP_HOST': 's9.domain.by', 'FTP_DIR': '/',
               'FTP_TEST_IP': '93.84.119.244'}
        with patch.dict(os.environ, env), patch.object(d.socket, 'getaddrinfo', return_value=[(None, None, None, None, ('93.84.119.244', 443))]):
            self.assertEqual(d.resolve_profile()['name'], 's9')
        with patch.dict(os.environ, dict(env, FTP_DIR='/public_html')), patch.object(d.socket, 'getaddrinfo', return_value=[(None, None, None, None, ('93.84.119.244', 443))]):
            with self.assertRaises(ValueError):
                d.resolve_profile()
        with patch.dict(os.environ, dict(env, FTP_TEST_IP='93.84.119.237')), patch.object(d.socket, 'getaddrinfo', return_value=[(None, None, None, None, ('93.84.119.244', 443))]):
            with self.assertRaises(ValueError):
                d.resolve_profile()

    def test_s9_remote_root_is_public_and_contains_no_private_configs(self):
        profile = d.PROFILES['s9']
        ftp = FakeFTP({'/index.html': (b'index', '644'), '/sendmail.php': (b'php', '644'),
                       '/cms.php': (b'php', '644'), '/cms-query.json': (b'{}', '644')})
        d.check_remote(ftp, profile)
        ftp.files['/' + d.CMS_CONFIG] = (b'secret', '600')
        with self.assertRaises(ValueError):
            d.check_remote(ftp, profile)

    def test_s9_asset_state_is_0600_and_http_blocked(self):
        profile = d.PROFILES['s9']
        ftp = FakeFTP({})
        state = {'version': 1, 'entries': ['index.html'], 'assets': {}}
        blocked = []
        with patch.object(d, 'check_public_file_blocked', side_effect=lambda path: blocked.append(path)):
            d.save_asset_state(ftp, state, profile)
        self.assertEqual(ftp.files['/' + d.ASSET_STATE], (json.dumps(state, sort_keys=True, separators=(',', ':')).encode() + b'\n', '600'))
        self.assertIn(d.ASSET_STATE, blocked)

    def test_s9_state_visibility_probe_checks_non_dotfile_0600(self):
        profile = d.PROFILES['s9']
        ftp = FakeFTP({})
        checked = []
        with patch.object(d, 'check_public_file_blocked', side_effect=lambda path: checked.append(path)):
            d.check_state_visibility_probe(ftp, profile)
        self.assertEqual(len(checked), 1)
        self.assertTrue(checked[0].startswith(d.ASSET_STATE + '.probe-'))
        self.assertEqual(ftp.files, {})

    def test_s9_protected_asset_state_must_not_be_public(self):
        profile = d.PROFILES['s9']
        ftp = FakeFTP({'/index.html': (b'index', '644'), '/sendmail.php': (b'php', '644'),
                       '/cms.php': (b'php', '644'), '/cassette-asset-state.json': (b'{}', '600')})
        with patch.object(d, 'check_public_file_blocked') as blocked:
            d.check_remote(ftp, profile)
        blocked.assert_called_once_with(d.ASSET_STATE)

    def test_s9_replace_stages_hidden_file_in_ftp_root_and_checks_it(self):
        profile = d.PROFILES['s9']
        ftp = FakeFTP({})
        source = self.root / 'index.html'
        checked = []
        with patch.object(d, 'check_public_file_blocked', side_effect=lambda path: checked.append(path)):
            d.replace(ftp, '/assets/app.js', source, '644', profile)
        self.assertEqual(ftp.files['/assets/app.js'], (b'index', '644'))
        self.assertEqual(len(checked), 1)
        self.assertTrue(checked[0].startswith('.cassette-deploy-'))
        self.assertFalse(any('.cassette-deploy-' in path for path in ftp.files))

    def test_s9_rename_probe_checks_cross_directory_targets(self):
        profile = d.PROFILES['s9']
        ftp = FakeFTP({'/assets/existing': (b'keep', '644'), '/.well-known/existing': (b'keep', '644')})
        checked = []
        with patch.object(d, 'check_public_file_blocked', side_effect=lambda path: checked.append(path)):
            d.check_rename_probe(ftp, profile)
        self.assertEqual(ftp.files, {'/assets/existing': (b'keep', '644'), '/.well-known/existing': (b'keep', '644')})
        self.assertTrue(any(path.startswith('assets/.cassette-deploy-target-') for path in checked))
        self.assertTrue(any(path.startswith('.well-known/.cassette-deploy-target-') for path in checked))

    def test_s9_replace_aborts_if_staging_file_is_public(self):
        profile = d.PROFILES['s9']
        ftp = FakeFTP({'/index.html': (b'old', '644')})
        with patch.object(d, 'check_public_file_blocked', side_effect=ValueError('public temp')):
            with self.assertRaises(ValueError):
                d.replace(ftp, '/index.html', self.root / 'index.html', '644', profile)
        self.assertEqual(ftp.files['/index.html'], (b'old', '644'))
        self.assertFalse(any('.cassette-deploy-' in path for path in ftp.files))

    def test_s9_deploy_never_uploads_private_php_configs(self):
        with tempfile.TemporaryDirectory() as temp:
            events = []
            profile = d.PROFILES['s9']
            env = {'FTP_PROFILE': 's9', 'FTP_HOST': 's9.domain.by', 'FTP_DIR': '/',
                   'FTP_TEST_IP': '93.84.119.244', 'FTP_USERNAME': 'test', 'FTP_PASSWORD': 'test',
                   'FTP_ASSET_CLEANUP': 'true'}
            def replace(ftp, dest, source, mode, selected_profile):
                events.append((dest, mode))
            def begin(*args):
                events.append(('state', None))
                return {'version': 1, 'entries': [], 'assets': {}}, set(), set()
            with ExitStack() as stack:
                stack.enter_context(patch.dict(os.environ, env))
                stack.enter_context(patch.object(d.socket, 'getaddrinfo', return_value=[(None, None, None, None, ('93.84.119.244', 443))]))
                stack.enter_context(patch.object(sys, 'argv', ['deploy-ftps.py', 'deploy', '--dist', str(self.root)]))
                stack.enter_context(patch.object(d, 'FTP_TLS', return_value=MagicMock()))
                stack.enter_context(patch.object(d, 'check_remote'))
                stack.enter_context(patch.object(d, 'check_rename_probe'))
                stack.enter_context(patch.object(d, 'check_state_visibility_probe'))
                stack.enter_context(patch.object(d, 'ensure_parent'))
                stack.enter_context(patch.object(d, 'replace', side_effect=replace))
                stack.enter_context(patch.object(d, 'begin_asset_deploy', side_effect=begin))
                stack.enter_context(patch.object(d, 'finish_asset_deploy'))
                stack.enter_context(patch.object(d, 'check_public_query', side_effect=lambda source: events.append(('query', None))))
                stack.enter_context(patch.object(d, 'check_public_cms'))
                stack.enter_context(patch.object(d, 'check_public_route'))
                stack.enter_context(patch.object(d, 'check_public_seo'))
                stack.enter_context(patch.object(d, 'check_public_mail'))
                self.assertEqual(d.main(), 0)
            destinations = [event[0] for event in events if isinstance(event[0], str)]
            self.assertNotIn('/' + d.CONFIG, destinations)
            self.assertNotIn('/' + d.CMS_CONFIG, destinations)
            self.assertIn('/' + d.CMS_QUERY_FILE, destinations)


class AssetCleanupTests(unittest.TestCase):
    A = 'assets/index-AAAAAAAA.js'
    B = 'assets/index-BBBBBBBB.js'
    C = 'assets/FeedbackPage-CCCCCCCC.css'
    FONT = 'assets/font-DDDDDDDD.woff2'
    UNKNOWN = 'assets/manual-ZZZZZZZZ.js'
    DAY = 24 * 60 * 60
    START = 1_800_000_000

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / 'assets').mkdir()
        self.ftp = FakeFTP()
        self.state_path = '/' + d.ASSET_STATE

    def remote(self, path):
        return d.PUBLIC + '/' + path

    def begin(self, assets, entries=('index.html',)):
        for path in assets:
            (self.root / path).write_bytes(path.encode())
        return d.begin_asset_deploy(self.ftp, self.root, list(assets) + list(entries))

    def publish(self, assets, entries=('index.html',), *, now=None, success=True, enabled=True):
        state, current, roots = self.begin(assets, entries)
        for path in assets:
            self.ftp.files[self.remote(path)] = (path.encode(), '644')
        for path in entries:
            self.ftp.files[self.remote(path)] = (b'entry', '644')
        if success:
            with patch.object(d.time, 'time', return_value=self.START if now is None else now):
                d.finish_asset_deploy(self.ftp, state, current, roots, enabled)
        return d.load_asset_state(self.ftp)

    def test_scope_and_first_deploy_never_adopts_legacy(self):
        for path in (self.UNKNOWN, 'assets/app.js', 'media/cms/image-12345678.webp',
                     'js/cassette-analytics.js', 'cms.php', '.htaccess'):
            self.ftp.files[self.remote(path)] = (b'legacy', '644')
            self.assertEqual(d.managed_asset(path), path == self.UNKNOWN)
        for path in ('assets/../index-AAAAAAAA.js', '/assets/index-AAAAAAAA.js',
                     'assets/x/y-AAAAAAAA.js', 'assets/index-AAAAAAAA.js.map', 'assets/index-AAAAAAAA.php'):
            self.assertFalse(d.managed_asset(path))
        self.assertTrue(d.managed_asset('assets/runtime-core.esm-bundler-C44GrpHW.js'))
        self.assertTrue(d.managed_asset('assets/axios-C4IGSKkc.js'))
        self.assertTrue(d.managed_asset('assets/font-D-x-0Q06.woff2'))
        state = self.publish([self.A, self.FONT])
        self.assertEqual(set(state['assets']), {self.A, self.FONT})
        self.assertEqual(self.ftp.files[self.state_path][1], '600')
        state = self.publish([self.B], now=self.START + self.DAY)
        self.assertEqual(state['assets'][self.A]['retired_at'], self.START + self.DAY)
        self.publish([self.B], now=self.START + 9 * self.DAY)
        self.assertNotIn(self.remote(self.A), self.ftp.files)
        self.assertNotIn(self.remote(self.FONT), self.ftp.files)
        for path in (self.UNKNOWN, 'assets/app.js', 'media/cms/image-12345678.webp',
                     'js/cassette-analytics.js', 'cms.php', '.htaccess', self.B):
            self.assertIn(self.remote(path), self.ftp.files)

    def test_grace_starts_at_retirement_not_upload(self):
        self.publish([self.A])
        retirement = self.START + 30 * self.DAY
        state = self.publish([self.B], now=retirement)
        self.assertEqual(state['assets'][self.A]['retired_at'], retirement)
        self.publish([self.B], now=retirement + d.ASSET_GRACE_SECONDS - 1)
        self.assertIn(self.remote(self.A), self.ftp.files)
        state = self.publish([self.B], now=retirement + d.ASSET_GRACE_SECONDS)
        self.assertNotIn(self.remote(self.A), self.ftp.files)
        self.assertNotIn(self.A, state['assets'])
        self.assertIsNone(state['assets'][self.B]['retired_at'])

    def test_failed_publish_preserves_previous_and_new_build(self):
        self.publish([self.A])
        state = self.publish([self.B], now=self.START + self.DAY, success=False)
        self.assertIsNone(state['assets'][self.A]['retired_at'])
        self.assertIsNone(state['assets'][self.B]['retired_at'])
        state = self.publish([self.C], now=self.START + 30 * self.DAY)
        self.assertEqual(state['assets'][self.A]['retired_at'], self.START + 30 * self.DAY)
        self.assertEqual(state['assets'][self.B]['retired_at'], self.START + 30 * self.DAY)
        self.assertIn(self.remote(self.A), self.ftp.files)
        self.assertIn(self.remote(self.B), self.ftp.files)

    def test_rollback_reactivates_even_expired_asset(self):
        self.publish([self.A])
        self.publish([self.B], now=self.START + self.DAY)
        state = self.publish([self.A], now=self.START + 30 * self.DAY)
        self.assertIsNone(state['assets'][self.A]['retired_at'])
        self.assertIn(self.remote(self.A), self.ftp.files)
        state = self.publish([self.C], now=self.START + 31 * self.DAY)
        self.assertEqual(state['assets'][self.A]['retired_at'], self.START + 31 * self.DAY)
        self.assertIn(self.remote(self.A), self.ftp.files)

    def test_retained_entry_pauses_cleanup_until_removed(self):
        old = 'retired/index.html'
        self.publish([self.A], ('index.html', old))
        state = self.publish([self.B], now=self.START + 10 * self.DAY)
        self.assertIsNone(state['assets'][self.A]['retired_at'])
        self.assertIn(old, state['entries'])
        del self.ftp.files[self.remote(old)]
        state = self.publish([self.B], now=self.START + 20 * self.DAY)
        self.assertEqual(state['assets'][self.A]['retired_at'], self.START + 20 * self.DAY)
        self.assertNotIn(old, state['entries'])
        self.assertIn(self.remote(self.A), self.ftp.files)

    def test_checksum_and_regular_file_guard(self):
        self.publish([self.A, self.C])
        self.publish([self.B], now=self.START + self.DAY)
        self.ftp.files[self.remote(self.A)] = (b'manual modification', '644')
        self.ftp.files[self.remote(self.C)] = (self.C.encode(), 'link')
        state = self.publish([self.B], now=self.START + 10 * self.DAY)
        self.assertIn(self.A, state['assets'])
        self.assertIn(self.C, state['assets'])
        self.assertIn(self.remote(self.A), self.ftp.files)
        self.assertIn(self.remote(self.C), self.ftp.files)

    def test_disabled_then_enabled_and_already_absent(self):
        self.publish([self.A, self.C])
        self.publish([self.B], now=self.START + self.DAY, enabled=False)
        state = self.publish([self.B], now=self.START + 10 * self.DAY, enabled=False)
        self.assertEqual(state['assets'][self.A]['retired_at'], self.START + self.DAY)
        self.assertIn(self.remote(self.A), self.ftp.files)
        del self.ftp.files[self.remote(self.C)]
        state = self.publish([self.B], now=self.START + 11 * self.DAY)
        self.assertNotIn(self.A, state['assets'])
        self.assertNotIn(self.C, state['assets'])

    def test_invalid_or_unreadable_state_aborts_before_upload(self):
        invalid = {'version': 1, 'entries': ['index.html'], 'assets': {
            '../cms.php': {'sha256': '0' * 64, 'retired_at': 0}}}
        for raw, mode in ((b'not json', '600'), (json.dumps(invalid).encode(), '600'),
                          (b'{}', '644')):
            self.ftp.files[self.state_path] = (raw, mode)
            before = self.ftp.files.copy()
            with self.assertRaises(ValueError):
                self.begin([self.A])
            self.assertEqual(self.ftp.files, before)

    def test_atomic_state_write_failure_preserves_previous_state(self):
        self.publish([self.A])
        before = self.ftp.files.copy()
        self.ftp.corrupt = True
        with self.assertRaises(ValueError):
            self.begin([self.B])
        self.assertEqual(self.ftp.files, before)

    def test_empty_managed_build_does_not_change_state(self):
        self.publish([self.A])
        before = self.ftp.files.copy()
        with self.assertRaises(ValueError):
            d.begin_asset_deploy(self.ftp, self.root, ['index.html', 'assets/app.js'])
        self.assertEqual(self.ftp.files, before)

    def test_delete_error_keeps_record_for_next_deploy(self):
        self.publish([self.A])
        self.publish([self.B], now=self.START + self.DAY)
        self.ftp.fail_delete = True
        with self.assertRaises(error_perm):
            self.publish([self.B], now=self.START + 10 * self.DAY)
        self.assertIn(self.A, d.load_asset_state(self.ftp)['assets'])
        self.assertIn(self.remote(self.A), self.ftp.files)
        self.ftp.fail_delete = False
        self.publish([self.B], now=self.START + 11 * self.DAY)
        self.assertNotIn(self.remote(self.A), self.ftp.files)


if __name__ == '__main__':
    unittest.main(verbosity=2)
