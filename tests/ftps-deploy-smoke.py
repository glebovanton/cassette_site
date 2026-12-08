#!/usr/bin/env python3
"""Offline tests: build inventory and simulated FTPS file replacement."""
from ftplib import error_perm
import importlib.util
import os
from pathlib import Path
import tempfile
import sys
import unittest
from unittest.mock import patch, MagicMock
from contextlib import ExitStack

sys.dont_write_bytecode = True

spec = importlib.util.spec_from_file_location('deploy_ftps', Path(__file__).resolve().parents[1] / 'scripts/deploy-ftps.py')
d = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d)


class FakeFTP:
    def __init__(self):
        self.files = {'/cassette-mail-config.php': (b'old', '600')}
        self.corrupt = False
        self.fail_chmod = False
        self.fail_rename = False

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
        callback(('-rw-------' if mode == '600' else '-rw-r--r--') + ' 1 u g 0 Dec 8 00:00 ' + path)

    def retrbinary(self, command, callback):
        callback(self.files[command.split(' ', 1)[1]][0])

    def rename(self, old, new):
        if self.fail_rename:
            raise error_perm('550 denied')
        self.files[new] = self.files.pop(old)

    def delete(self, path):
        if path not in self.files:
            raise error_perm('550 absent')
        del self.files[path]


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
        for relative in d.SEO_FILES:
            (self.root / relative).write_text('seo')

    def test_inventory_order(self):
        (self.root / 'assets').mkdir()
        (self.root / 'assets/app.js').write_text('js')
        (self.root / 'assets/app.js.map').write_text('map')
        (self.root / '.htaccess').write_text('keep remote')
        self.assertEqual(d.inventory(self.root), [*sorted(['assets/app.js', *d.ROUTE_ENTRIES, *d.SEO_FILES]), 'cms.php', 'sendmail.php', 'index.html'])

    def test_inventory_rejects_private_and_unexpected_php(self):
        for name in ('cassette-mail-config.php', '.env', 'bad.php', 'cms.json', 'cassette-cms-config.json', 'cassette-cms-cache.json', 'cassette-cms-refresh.lock', 'cassette-cms-temp-123'):
            p = self.root / name
            p.write_text('x')
            with self.assertRaises(ValueError):
                d.inventory(self.root)
            p.unlink()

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
        (self.root / 'sitemap.xml').unlink()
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

    def test_deploy_cms_before_index(self):
        for healthy, routes_healthy in ((True, True), (False, True), (True, False)):
            with tempfile.TemporaryDirectory() as private:
                cfg = Path(private) / 'mail.php'
                cms = Path(private) / 'cms.json'
                for path in (cfg, cms):
                    path.write_text('fixture')
                    path.chmod(0o600)
                events = []
                def replace(ftp, dest, source, mode):
                    events.append((dest, mode))
                def probe():
                    events.append(('health', None))
                    if not healthy:
                        raise ValueError('CMS offline')
                def route_probe(relative, source):
                    events.append(('route ' + relative, None))
                    if not routes_healthy:
                        raise ValueError('Direct route unavailable')
                with ExitStack() as stack:
                    stack.enter_context(patch.dict(os.environ, {'FTP_HOST': d.HOST, 'FTP_DIR': d.PUBLIC,
                                                               'FTP_USERNAME': 'test', 'FTP_PASSWORD': 'test'}))
                    stack.enter_context(patch.object(sys, 'argv', ['deploy-ftps.py', 'deploy', '--dist', str(self.root),
                                                                   '--config', str(cfg), '--cms-config', str(cms)]))
                    for name in ('check_remote', 'check_cross_directory_rename', 'ensure_parent'):
                        stack.enter_context(patch.object(d, name))
                    stack.enter_context(patch.object(d, 'FTP_TLS', return_value=MagicMock()))
                    stack.enter_context(patch.object(d, 'replace', side_effect=replace))
                    stack.enter_context(patch.object(d, 'check_public_cms', side_effect=probe))
                    stack.enter_context(patch.object(d, 'check_public_route', side_effect=route_probe))
                    stack.enter_context(patch.object(d, 'check_public_seo', side_effect=lambda rel, source: events.append(('seo ' + rel, None))))
                    result = d.main()
                expected = [('/' + d.CMS_CONFIG, '600'), (d.PUBLIC + '/cms.php', '644'), ('health', None)]
                if healthy:
                    for relative in d.ROUTE_ENTRIES:
                        expected.extend([(d.PUBLIC + '/' + relative, '644'), ('route ' + relative, None)])
                        if not routes_healthy:
                            break
                if healthy and routes_healthy:
                    for relative in d.SEO_FILES:
                        expected.extend([(d.PUBLIC + '/' + relative, '644'), ('seo ' + relative, None)])
                    expected.extend([('/' + d.CONFIG, '600'), (d.PUBLIC + '/sendmail.php', '644'),
                                     (d.PUBLIC + '/index.html', '644')])
                self.assertEqual(result, 0 if healthy and routes_healthy else 1)
                self.assertEqual(events, expected)

    def test_cross_directory_probe(self):
        ftp = FakeFTP()
        d.check_cross_directory_rename(ftp)
        self.assertEqual(ftp.files, {'/cassette-mail-config.php': (b'old', '600')})


if __name__ == '__main__':
    unittest.main(verbosity=2)
