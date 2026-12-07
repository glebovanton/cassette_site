#!/usr/bin/env python3
"""Offline tests: build inventory and simulated FTPS file replacement."""
from ftplib import error_perm
import importlib.util
from pathlib import Path
import tempfile
import sys
import unittest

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

    def test_inventory_order(self):
        (self.root / 'assets').mkdir()
        (self.root / 'assets/app.js').write_text('js')
        (self.root / 'assets/app.js.map').write_text('map')
        (self.root / '.htaccess').write_text('keep remote')
        self.assertEqual(d.inventory(self.root), ['assets/app.js', 'sendmail.php', 'index.html'])

    def test_inventory_rejects_private_and_unexpected_php(self):
        for name in ('cassette-mail-config.php', '.env', 'bad.php', 'cms.json'):
            p = self.root / name
            p.write_text('x')
            with self.assertRaises(ValueError):
                d.inventory(self.root)
            p.unlink()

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

    def test_cross_directory_probe(self):
        ftp = FakeFTP()
        d.check_cross_directory_rename(ftp)
        self.assertEqual(ftp.files, {'/cassette-mail-config.php': (b'old', '600')})


if __name__ == '__main__':
    unittest.main(verbosity=2)
