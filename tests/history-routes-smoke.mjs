import assert from 'node:assert/strict';
import { mkdtemp, mkdir, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createRouteEntries } from '../scripts/create-route-entries.mjs';
import { legacyHistoryTarget, pagePaths } from '../src/router/history-compat.js';

const legacy = (url) => legacyHistoryTarget(new URL(url, 'https://cassette.by/'));
assert.equal(legacy('/#/'), '/');
assert.equal(legacy('/#/students'), '/students/');
assert.equal(legacy('/#/feedback/'), '/feedback/');
assert.equal(legacy('/#/temp'), '/temp/');
assert.equal(legacy('/?utm_source=old#/students?x=1#bio'), '/students/?utm_source=old&x=1#bio');
assert.equal(legacy('/#/students#bio'), '/students/#bio');
assert.equal(legacy('/index.html#/?x=1'), '/?x=1');
for (const url of ['/students/', '/#bio', '/#//evil.example', '/#/cms.php', '/#/../feedback', '/#/unknown', '/feedback/#/']) {
  assert.equal(legacy(url), null, url);
}

const dir = await mkdtemp(join(tmpdir(), 'cassette-routes-'));
try {
  await mkdir(join(dir, 'assets'));
  const entry = '<!doctype html><link rel=preload data-cassette-hero-preload href=/media/hero.webp><link href=/icons/favicon.ico rel=icon><script type=module src="/assets/index.js"></script>';
  await writeFile(join(dir, 'index.html'), entry);
  await createRouteEntries(dir);
  assert.equal(await readFile(join(dir, 'index.html'), 'utf8'), entry);
  for (const route of Object.values(pagePaths)) {
    const html = await readFile(join(dir, route.slice(1, -1), 'index.html'), 'utf8');
    assert.ok(html.includes('src="/assets/index.js"'));
    assert.ok(html.includes('href=/icons/favicon.ico'));
    assert.ok(!html.includes('hero.webp'));
  }
  await writeFile(join(dir, 'index.html'), '<script src="assets/index.js"></script>');
  await assert.rejects(createRouteEntries(dir), /Relative resource/);
} finally {
  await rm(dir, { recursive: true, force: true });
}
console.log('HISTORY ROUTES SMOKE: OK (legacy links, query/anchors, route entries, root-relative resources)');
