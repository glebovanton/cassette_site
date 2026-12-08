import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const read = (file) => readFileSync(new URL(`../${file}`, import.meta.url), 'utf8');
const player = read('src/components/CassettePlayer.vue');
const feedback = read('src/pages/FeedbackPage.vue');
const video = player.match(/<video\s[\s\S]*?>/)?.[0];
assert.ok(video, 'Native video element required');
for (const attribute of ['controls', 'playsinline', 'webkit-playsinline', 'preload="none"', ':src="videoSrc"']) {
  assert.ok(video.includes(attribute), `Missing video attribute: ${attribute}`);
}
assert.ok(!/\bautoplay\b/.test(video), 'Video must not autoplay');
assert.ok(video.includes(':poster="thumbnail || defaultThumbnail"'));
assert.ok(video.includes('@error="failed = true"'));
assert.ok(video.includes('@loadedmetadata="failed = false"'));
assert.ok(player.includes('v-if="failed"'));
assert.ok(player.includes('padding-top: 75%'), 'Reserve the original 4:3 frame');
assert.equal((player.match(/<a :href="videoSrc">/g) || []).length, 2, 'Provide a direct MP4 fallback');
assert.ok(feedback.includes(':key="client.video.url"'), 'Reset player when source changes');
assert.ok(feedback.includes(':thumbnail="client.imgsrc?.url"'), 'Keep the fallback poster when no image is present');
assert.ok(feedback.includes(':fallback-label='), 'Provide localized fallback');
const pkg = JSON.parse(read('package.json'));
const lock = JSON.parse(read('package-lock.json'));
for (const manifest of [pkg, lock.packages?.[''] || {}]) {
  for (const field of ['dependencies', 'devDependencies', 'optionalDependencies']) {
    assert.ok(!manifest[field]?.['video.js'], 'Remove Video.js from the manifest and lock');
  }
}
assert.ok(!Object.keys(lock.packages || {}).some((key) => /(?:^|\/)node_modules\/video\.js$/.test(key)), 'Video.js must not remain in the lockfile');
function scan(dir) {
  for (const item of readdirSync(dir, { withFileTypes: true })) {
    const path = join(dir, item.name);
    if (item.isDirectory()) scan(path);
    else if (/\.(?:vue|[cm]?js|tsx?|css|scss|sass)$/.test(item.name)) {
      assert.ok(!/\bvideo\.js\b|\bvideojs\b|\bvideo-js\b|\bvjs-/.test(readFileSync(path, 'utf8')), `Legacy player reference in ${path}`);
    }
  }
}
scan(fileURLToPath(new URL('../src', import.meta.url)));
console.log('NATIVE PLAYER SMOKE: OK (markup, fallback, layout, localization, dependency removal)');
