import assert from 'node:assert/strict';
import { readFileSync, existsSync } from 'node:fs';
import { socials, homeSocials } from '../src/site/socials.js';
import { loadingPlaceholder, defaultThumbnail } from '../src/statics/consts.js';
const read = file => readFileSync(new URL(`../${file}`, import.meta.url), 'utf8');
const paths = [loadingPlaceholder, defaultThumbnail, ...socials.map(s => `/media/icons/${s.id}.svg`), ...Array.from(read('index.html').matchAll(/href="(\/media\/icons\/[^\"]+)"/g), m => m[1])];
for (const path of paths) assert.ok(existsSync(new URL(`../public${path}`, import.meta.url)), path);
assert.equal(homeSocials.length, 4);
assert.equal(new Set(socials.map(s => s.id)).size, 5);
for (const file of ['src/pages/IndexPage.vue', 'src/components/CustomFooter.vue', 'src/components/TeachersSection.vue']) {
  assert.ok(read(file).includes('SocialIcon'));
  assert.ok(!/\bfab\b|\bfa-(facebook|vk|instagram|telegram|viber)/.test(read(file)), file);
}
console.log('ICON SMOKE: OK');
