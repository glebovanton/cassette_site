import assert from 'node:assert/strict';
import { mkdtemp, mkdir, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createRouteEntries } from '../scripts/create-route-entries.mjs';
import { legacyHistoryTarget } from '../src/router/history-compat.js';
import { site, allPages, pagePath, pageInfo, localeCodes, serviceIds, articleIds } from '../src/site/pages.js';
import { safeJson } from '../scripts/render-site.mjs';
import { optimizedUrl, prepareCmsMedia } from '../scripts/prepare-cms-media.mjs';
import { localizeCmsImages } from '../src/site/cms-media.js';
import { applyPageSeo } from '../src/site/browser-seo.js';
import { HOMEPAGE_QUERY } from '../src/statics/consts.js';

const legacy = (url) => legacyHistoryTarget(new URL(url, site.origin));
assert.equal(legacy('/#/'), '/');
assert.equal(legacy('/#/students'), '/students/');
assert.equal(legacy('/#/feedback/'), '/feedback/');
assert.equal(legacy('/#/temp'), '/');
assert.equal(legacy('/#/temp/?utm_source=old'), '/?utm_source=old');
assert.equal(legacy('/#/temp#contact'), '/#contact');
assert.equal(legacy('/?utm_source=old#/students?x=1#bio'), '/students/?utm_source=old&x=1#bio');
assert.equal(legacy('/#/students#bio'), '/students/#bio');
assert.equal(legacy('/index.html#/?x=1'), '/?x=1');
for (const url of ['/students/', '/#bio', '/#//evil.example', '/#/cms.php', '/#/../feedback', '/#/unknown', '/feedback/#/']) {
  assert.equal(legacy(url), null, url);
}
assert.equal(pagePath('home', 'ru'), '/ru/');
assert.equal(pagePath('guitar', 'be'), '/guitar/');
assert.equal(pagePath('choir', 'ru'), '/ru/choir/');
assert.equal(new Set(allPages().map((page) => page.path)).size, allPages().length);
assert.equal(new Set(allPages().map((page) => page.title)).size, allPages().length);
assert.ok(!safeJson({ value: '</script><script>' }).includes('<'));

const source = 'https://www.datocms-assets.com/27243/teacher.jpg';
const second = 'https://www.datocms-assets.com/27243/student.jpg';
const newSource = 'https://www.datocms-assets.com/27243/new.jpg';
const hostile = 'https://www.datocms-assets.com.evil.example/27243/image.jpg';
const testImage = await readFile(new URL('../public/media/cassette-logo-405-d9c951bdfb.webp', import.meta.url));
const cms = {
  allTeachers: [{ imgsrc: { url: source } }, { imgsrc: { url: hostile } }],
  allStudents: [{ imgsrc: { url: second }, _allNameLocales: [{ locale: 'ru', value: '<Имя>' }, { locale: 'Bel', value: 'Імя' }], _allDescriptionLocales: [{ locale: 'ru', value: 'Русский текст' }, { locale: 'Bel', value: 'Беларускі тэкст' }] }],
  allFeedbacks: [{ name: 'Author', description: '<script>bad</script>', video: { url: 'https://www.datocms-assets.com/27243/test.mp4' } }],
  allServices: [], allPrices: [],
};
assert.ok(optimizedUrl(source, 640).includes('fm=webp'));
for (const url of [hostile, 'https://www.datocms-assets.com/other/image.jpg', `${source}?w=200`, 'http://www.datocms-assets.com/27243/image.jpg', cms.allFeedbacks[0].video.url]) assert.equal(optimizedUrl(url, 640), null);

const dir = await mkdtemp(join(tmpdir(), 'cassette-routes-'));
try {
  await mkdir(join(dir, 'assets'));
  const entry = '<!doctype html><html data-cassette-spa lang=be translate=no><head><title>Old title</title><meta name=description content="Old"><link rel=preload data-cassette-hero-preload href=/media/hero.webp><link href=/icons/favicon.ico rel=icon><link rel="stylesheet" href="/css/cassette-banner.css"><script defer src="/js/cassette-analytics.js"></script><script type=module src="/assets/index.js"></script></head><body><div id="cassette-banners" class="cassette-banner-stack"></div><div id=q-app></div></body></html>';
  await writeFile(join(dir, 'index.html'), entry);
  const requested = [];
  const mapping = await prepareCmsMedia(dir, cms, async (url, opts) => {
    requested.push(url);
    assert.equal(opts.redirect, 'error');
    if (url.includes('student.jpg')) return new Response('CDN unavailable', { status: 503 });
    return new Response(testImage, { headers: { 'content-type': 'image/webp' } });
  });
  assert.equal(requested.length, 2);
  assert.equal(Object.keys(mapping).length, 1);
  assert.match(mapping[source], /^\/media\/cms\/[a-f0-9]{32}\.webp$/);
  assert.deepEqual(await readFile(join(dir, mapping[source])), testImage);
  const localized = localizeCmsImages(cms, mapping);
  assert.equal(localized.allTeachers[0].imgsrc.url, mapping[source]);
  assert.equal(localized.allTeachers[0].imgsrc.originalUrl, source);
  assert.equal(cms.allTeachers[0].imgsrc.url, source);
  assert.equal(localized.allStudents[0].imgsrc.url, second);
  assert.equal(localized.allFeedbacks[0].video.url, cms.allFeedbacks[0].video.url);
  assert.equal(localizeCmsImages({ allTeachers: [{ imgsrc: { url: newSource } }] }, mapping).allTeachers[0].imgsrc.url, newSource);
  assert.equal(localizeCmsImages(cms, { [source]: 'https://evil.example/x.webp' }).allTeachers[0].imgsrc.url, source);
  await createRouteEntries(dir, { cms, mapping });
  const sitemap = await readFile(join(dir, 'sitemap.xml'), 'utf8');
  const cmsQuery = JSON.parse(await readFile(join(dir, 'cms-query.json'), 'utf8'));
  assert.equal(cmsQuery.query, HOMEPAGE_QUERY);
  const llms = await readFile(join(dir, 'llms.txt'), 'utf8');
  const ard = JSON.parse(await readFile(join(dir, '.well-known', 'ard.json'), 'utf8'));
  assert.match(llms, /^# Cassette /);
  assert.ok(llms.length > 50);
  const links = [...llms.matchAll(/\]\((https:\/\/[^)]+)\)/g)].map((match) => match[1]);
  assert.deepEqual(links.sort(), allPages().filter((page) => page.indexable).map((page) => page.canonical).sort());
  assert.equal(ard.entries.length, 1);
  const [resource] = ard.entries;
  assert.equal(resource.identifier, `urn:air:${new URL(site.origin).hostname}:information:studio-guide`);
  assert.equal(resource.type, 'text/plain');
  assert.equal(resource.url, site.origin + '/llms.txt');
  assert.ok(!('data' in resource));
  assert.equal(resource.representativeQueries.length, 4);
  const pages = allPages();
  assert.ok(pages.every((page) => page.id !== 'temp'));
  for (const path of ['temp/index.html', 'ru/temp/index.html']) {
    await assert.rejects(readFile(join(dir, path)), { code: 'ENOENT' });
  }
  assert.ok(!sitemap.includes('/temp/'));
  assert.equal((sitemap.match(/<loc>/g) || []).length, pages.filter((page) => page.indexable).length);
  assert.equal(await readFile(join(dir, 'robots.txt'), 'utf8'), `User-agent: *\nAllow: /\nSitemap: ${site.origin}/sitemap.xml\n`);
  for (const info of pages) {
    const html = await readFile(join(dir, info.path.slice(1), 'index.html'), 'utf8');
    assert.match(html, new RegExp(`<html[^>]*lang="${info.locale}"`), info.path);
    assert.equal((html.match(/src="\/js\/cassette-analytics\.js"/g) || []).length, 1, info.path);
    assert.equal((html.match(/href="\/css\/cassette-banner\.css"/g) || []).length, 1, info.path);
    assert.equal((html.match(/id="cassette-banners"/g) || []).length, 1, info.path);
    assert.equal(html.includes('data-cassette-spa'), info.kind === 'spa', info.path);
    assert.ok(html.includes(`<title>${info.title}</title>`), info.path);
    assert.equal((html.match(/<meta[^>]+name="description"/g) || []).length, 1, info.path);
    assert.equal((html.match(/<h1>/g) || []).length, 1, info.path);
    assert.ok(html.includes(`<h1>${info.h1}</h1>`), info.path);
    assert.ok(html.includes(`rel="canonical" href="${info.canonical}"`), info.path);
    assert.equal((html.match(/rel="ard"/g) || []).length, 1, info.path);
    assert.ok(html.includes(`rel="ard" href="${site.origin}/.well-known/ard.json"`), info.path);
    assert.ok(html.includes(`name="robots" content="${info.noindex ? 'noindex, follow' : 'index, follow'}"`));
    assert.equal(sitemap.includes(`<loc>${site.origin + info.path}</loc>`), info.indexable, info.path);
    for (const alt of info.alternates) assert.ok(html.includes(`hreflang="${alt.code}" href="${alt.href}"`), info.path);
    if (!info.alternates.length) assert.ok(!html.includes('rel="alternate"'), info.path);
    const schema = JSON.parse(html.match(/<script type="application\/ld\+json" data-cassette-seo>(.*?)<\/script>/s)[1]);
    assert.ok(schema['@graph'].some((node) => node['@type'] === 'LocalBusiness'));
    for (const code of localeCodes) assert.ok(html.includes(`href="${pagePath(info.id, code)}"`));
    if (info.kind !== 'spa') {
      assert.ok(!html.includes('/assets/index.js'), info.path);
      assert.ok(!html.includes('id=q-app'), info.path);
      if (info.kind === 'service') assert.ok(schema['@graph'].some((node) => node['@type'] === 'Service'));
      if (info.kind === 'article') {
        assert.ok(schema['@graph'].some(node => node['@type'] === 'Article'));
        assert.ok(html.includes(`href="${pagePath(info.service, info.locale)}"`));
      }
      assert.ok(html.includes(`href="${pagePath('home', info.locale)}?contact=1"`));
      assert.ok(html.includes(`href="${pagePath('home', info.locale)}?info=1"`));
    } else {
      assert.ok(html.includes('src="/assets/index.js"'), info.path);
      assert.ok(html.includes('cassette:snapshot:start'), info.path);
      assert.equal(html.includes('hero.webp'), info.id === 'home', info.path);
    }
    assert.ok(html.includes(`href="${pagePath('blog', info.locale)}"`));
    if (info.kind === 'blog') for (const id of articleIds) assert.ok(html.includes(`href="${pagePath(id, info.locale)}"`));
    if (info.kind === 'service') for (const id of articleIds.filter(id => site.pages[id].service === info.id)) assert.ok(html.includes(`href="${pagePath(id, info.locale)}"`));
    if (info.id === 'home') for (const id of serviceIds) assert.ok(html.includes(`href="${pagePath(id, info.locale)}"`));
    if (info.id === 'students' && info.locale === 'ru') assert.ok(html.includes('&lt;Имя&gt;'));
    if (info.id === 'feedback') assert.ok(html.includes('&lt;script&gt;bad&lt;/script&gt;'));
  }
  // Regeneration is idempotent and never duplicates metadata or snapshot content.
  const before = await readFile(join(dir, 'index.html'), 'utf8');
  await createRouteEntries(dir, { cms, mapping });
  assert.equal(await readFile(join(dir, 'index.html'), 'utf8'), before);
  assert.equal(await readFile(join(dir, 'llms.txt'), 'utf8'), llms);
  assert.deepEqual(JSON.parse(await readFile(join(dir, 'cms-query.json'), 'utf8')), cmsQuery);
  assert.deepEqual(JSON.parse(await readFile(join(dir, '.well-known', 'ard.json'), 'utf8')), ard);
  await writeFile(join(dir, 'index.html'), '<script src="assets/index.js"></script>');
  await assert.rejects(createRouteEntries(dir, { cms, mapping }), /Relative resource/);
} finally { await rm(dir, { recursive: true, force: true }); }

// A minimal DOM double verifies navigation updates existing metadata instead of accumulating tags.
const tags = [];
const doc = {
  documentElement: { lang: '', setAttribute() {}, classList: { add() {} } },
  head: { querySelectorAll: () => [...tags], appendChild: (node) => tags.push(node) },
  createElement: (name) => ({ name, attrs: {}, setAttribute(k, v) { this.attrs[k] = v; }, remove() { tags.splice(tags.indexOf(this), 1); } }),
};
applyPageSeo({ meta: { pageId: 'home', locale: 'ru' } }, doc);
assert.equal(doc.title, pageInfo('home', 'ru').title);
assert.equal(doc.documentElement.lang, 'ru');
assert.ok(tags.some((tag) => tag.attrs.href === `${site.origin}/ru/` && tag.attrs.rel === 'canonical'));
applyPageSeo({ meta: { pageId: 'students', locale: 'be' } }, doc);
assert.equal(tags.filter((tag) => tag.attrs.rel === 'canonical').length, 1);
assert.equal(doc.documentElement.lang, 'be');
applyPageSeo({ meta: {} }, doc);
assert.equal(tags.length, 1);
assert.equal(tags[0].attrs.content, 'noindex, follow');
console.log('HISTORY / SEO / CMS MEDIA SMOKE: OK (legacy links, locale URLs, static HTML, canonical, hreflang, sitemap, public CMS query, escaping, idempotency, fallback, browser metadata)');
