import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { allPages, headTags } from '../src/site/pages.js';
import { renderService } from '../scripts/render-site.mjs';
for (const info of allPages()) {
  const tags = headTags(info).map(([, attrs]) => attrs);
  const image = tags.find(tag => tag.property === 'og:image').content;
  assert.equal(tags.find(tag => tag.name === 'twitter:image').content, image);
  const bytes = await readFile(new URL('../public' + new URL(image).pathname, import.meta.url));
  assert.equal(bytes.readUInt16BE(0), 0xffd8);
  assert.equal(tags.find(tag => tag.property === 'og:image:width').content, '1200');
  assert.equal(tags.find(tag => tag.property === 'og:image:height').content, '630');
  if (info.kind === 'service') {
    assert.ok(info.faq.length >= 6);
    const html = renderService(info);
    assert.ok(!html.includes('undefined BYN'));
    assert.equal((html.match(/<h3>[^<]/g) || []).length, info.faq.length);
  }
}
console.log('SOCIAL / FAQ SEO: OK');
