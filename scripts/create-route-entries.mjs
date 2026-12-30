import { mkdir, readFile, writeFile, copyFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { allPages, pageInfo } from '../src/site/pages.js';
import { localizeCmsImages } from '../src/site/cms-media.js';
import { prepareCmsMedia } from './prepare-cms-media.mjs';
import { HOMEPAGE_QUERY } from '../src/statics/consts.js';
import { escapeHtml, safeJson, renderSeo, renderSnapshot, renderService, renderSitemap, renderRobots, renderLlms, renderArd } from './render-site.mjs';

const APP = /(<div\b[^>]*\bid=(?:"q-app"|'q-app'|q-app)(?=[\s>])[^>]*>)\s*<\/div>/i;
const SEO_BLOCK = /<!--cassette:seo:start-->[\s\S]*?<!--cassette:seo:end-->/g;
const SNAPSHOT_BLOCK = /<!--cassette:snapshot:start-->[\s\S]*?<!--cassette:snapshot:end-->/g;
const DESCRIPTION = /<meta\b(?=[^>]*\bname=(?:"description"|'description'|description)(?=[\s/>]))[^>]*>/gi;

function renderSpa(template, info, cms, mapping) {
  const seo = `<!--cassette:seo:start-->${renderSeo(info)}<script id="cassette-media-map" type="application/json">${safeJson(mapping)}</script><!--cassette:seo:end-->`;
  let html = template.replace(SEO_BLOCK, '').replace(SNAPSHOT_BLOCK, '').replace(DESCRIPTION, '');
  html = html.replace(/(<html\b[^>]*\blang=)(?:"[^"]*"|'[^']*'|[^\s>]+)/i, `$1"${info.locale}"`);
  html = html.replace(/<title\b[^>]*>[\s\S]*?<\/title>/i, `<title>${escapeHtml(info.title)}</title>`);
  if (!APP.test(html) || !/<\/head>/i.test(html)) throw new Error('Expected Quasar SPA entry markup');
  html = html.replace(/<\/head>/i, `${seo}</head>`);
  if (info.id !== 'home') html = html.replace(/<link\b[^>]*\bdata-cassette-hero-preload\b[^>]*>/gi, '');
  return html.replace(APP, (_, opening) => `${opening}<!--cassette:snapshot:start-->${renderSnapshot(info, cms)}<!--cassette:snapshot:end--></div>`);
}

function checkResources(html) {
  for (const tag of html.matchAll(/<(?:script|link|img)\b[^>]*>/gi)) {
    const match = tag[0].match(/\b(?:src|href)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))/i);
    if (!match) continue;
    const url = match[1] ?? match[2] ?? match[3];
    if (!/^(?:\/|https?:|data:)/i.test(url)) throw new Error('Relative resource in SPA entry');
  }
}

// One manifest drives HTML generation, sitemap, runtime router and deployment.
export async function createRouteEntries(dist = resolve('dist/spa'), options = {}) {
  const root = await readFile(join(dist, 'index.html'), 'utf8');
  checkResources(root);
  const cms = options.cms ?? JSON.parse(await readFile(options.cmsPath ?? resolve('src/generated/cms.json'), 'utf8'));
  const mapping = options.mapping ?? await prepareCmsMedia(dist, cms, options.fetcher);
  const localized = localizeCmsImages(cms, mapping);
  const pricingDir = join(dist, 'js', 'pricing');
  await mkdir(pricingDir, { recursive: true });
  for (const file of ['unified-pricing.js', 'calculator-pricing.js', 'calculator-rate.js', 'service-pricing.js']) {
    await copyFile(new URL(`../src/site/${file}`, import.meta.url), join(pricingDir, file));
  }
  await copyFile(new URL('../src/cms-client.js', import.meta.url), join(dist, 'js', 'cms-client.js'));
  const pages = allPages();
  for (const info of pages.filter((page) => page.path !== '/')) {
    const dir = join(dist, info.path.slice(1, -1));
    await mkdir(dir, { recursive: true });
    const html = info.kind === 'spa' ? renderSpa(root, info, localized, mapping) : renderService(info, localized);
    checkResources(html);
    await writeFile(join(dir, 'index.html'), html);
  }
  await writeFile(join(dist, 'index.html'), renderSpa(root, pageInfo('home'), localized, mapping));
  await writeFile(join(dist, 'sitemap.xml'), renderSitemap(pages));
  // The GraphQL query is public site metadata; only the DatoCMS token stays private.
  await writeFile(join(dist, 'cms-query.json'), JSON.stringify({ query: HOMEPAGE_QUERY }) + '\n');
  await writeFile(join(dist, 'robots.txt'), renderRobots());
  await writeFile(join(dist, 'llms.txt'), renderLlms(pages));
  await mkdir(join(dist, '.well-known'), { recursive: true });
  await writeFile(join(dist, '.well-known', 'ard.json'), renderArd());
  console.log(`STATIC SITE ENTRIES: OK (${pages.length} pages, ${pages.filter((page) => page.indexable).length} sitemap URLs)`);
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  await createRouteEntries(process.argv[2] ? resolve(process.argv[2]) : undefined);
}
