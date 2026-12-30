import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { allPages, headTags, structuredData } from '../src/site/pages.js';
import { renderService } from '../scripts/render-site.mjs';
const profile = 'https://www.tiktok.com/@cassette.choir';
for (const info of allPages()) {
  const expected = ['choir', 'blog-choir'].includes(info.id);
  const html = renderService(info);
  const graph = structuredData(info)['@graph'];
  const page = graph.find(node => node['@type'] === 'WebPage');
  assert.equal(page.relatedLink, expected ? profile : undefined);
  assert.equal(html.includes(`href="${profile}"`), expected);
  assert.ok(!graph.find(node => node['@type'] === 'LocalBusiness').sameAs.includes(profile));
  if (expected) {
    assert.equal(html.split(`href="${profile}"`).length, 2);
    assert.ok(html.includes('target="_blank" rel="noopener noreferrer"'));
    assert.ok(html.includes(info.locale === 'ru' ? 'Смотреть хор Cassette в TikTok' : 'Глядзець хор Cassette у TikTok'));
    assert.ok(!html.includes('tiktok.com/embed'));
  }
  const tags = headTags(info).map(([, attrs]) => attrs);
  const image = tags.find(tag => tag.property === 'og:image').content;
  assert.equal(tags.find(tag => tag.name === 'twitter:image').content, image);
  const bytes = await readFile(new URL('../public' + new URL(image).pathname, import.meta.url));
  assert.equal(bytes.readUInt16BE(0), 0xffd8);
  assert.equal(tags.find(tag => tag.property === 'og:image:width').content, '1200');
  assert.equal(tags.find(tag => tag.property === 'og:image:height').content, '630');
  if (info.kind === 'service') {
    assert.ok(info.faq.length >= 6);
    assert.ok(!html.includes('undefined BYN'));
    assert.equal((html.match(/<h3>[^<]/g) || []).length, info.faq.length);
  }
}
console.log('SOCIAL / FAQ SEO: OK');
