import { choirSocialFor } from '../src/site/socials.js';
import { categoryFor, pricingFor, tariffText } from '../src/site/unified-pricing.js';
import { site, pagePath, localeCodes, serviceIds, articleIds, headTags, structuredData } from '../src/site/pages.js';

export function escapeHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[char]));
}
const e = escapeHtml;
export const safeJson = (value) => JSON.stringify(value).replace(/</g, '\\u003c');

export function renderSeo(info) {
  return headTags(info).map(([tag, attrs]) => `<${tag} data-cassette-seo ${Object.entries(attrs).map(([key, value]) => `${key}="${e(value)}"`).join(' ')}>`).join('\n')
    + `\n<script type="application/ld+json" data-cassette-seo>${safeJson(structuredData(info))}</script>`;
}

function languageLinks(info) {
  return `<nav class="cassette-static-language" aria-label="${e(site.locales[info.locale].language)}">${localeCodes.map((code) => `<a href="${pagePath(info.id, code)}" lang="${code}" hreflang="${code}"${code === info.locale ? ' aria-current="page"' : ''}>${e(site.locales[code].label)}</a>`).join('')}</nav>`;
}
function serviceLinks(locale, current) {
  return `<nav class="cassette-service-nav" aria-label="${e(site.locales[locale].directions)}">${serviceIds.filter((id) => id !== current).map((id) => `<a href="${pagePath(id, locale)}">${e(site.pages[id][locale].label)}</a>`).join('')}<a href="${pagePath('blog', locale)}">Блог</a></nav>`;
}
function logo(className = '') {
  return `<img class="${className}" src="${site.logo}" width="405" height="379" alt="${e(site.brand)}" decoding="async">`;
}
function actionLinks(locale) {
  const language = site.locales[locale];
  const home = pagePath('home', locale);
  return `<div class="cassette-static-actions"><a href="tel:${site.telephone}">${e(language.call)}</a><a href="${home}?contact=1">${e(language.book)}</a></div>`;
}
function address(locale) {
  const language = site.locales[locale];
  return `<section class="cassette-static-address"><h2>${e(language.contacts)}</h2><address><p>${e(site.address[locale])}</p><p>${e(site.hours[locale])}</p><a href="tel:${site.telephone}">${e(site.phoneLabel)}</a></address>${actionLinks(locale)}<p><a href="${pagePath('home', locale)}?info=1">${e(language.prices)}</a></p></section>`;
}
function footer(locale) {
  return `<footer class="cassette-static-footer"><a href="${pagePath('students', locale)}">${e(site.pages.students[locale].h1)}</a> · <a href="${pagePath('feedback', locale)}">${e(site.pages.feedback[locale].h1)}</a><p><a href="${pagePath('home', locale)}">${e(site.locales[locale].home)}</a></p></footer>`;
}
function header(info) {
  return `<header class="cassette-static-header"><a href="${pagePath('home', info.locale)}" aria-label="Cassette — ${e(site.locales[info.locale].home)}">${logo()}</a>${languageLinks(info)}</header>`;
}
function localValue(values, locale) {
  if (!Array.isArray(values)) return '';
  return values.find((item) => item?.locale === (locale === 'ru' ? 'ru' : 'Bel'))?.value ?? values[site.locales[locale].storeIndex]?.value ?? '';
}
function safeImage(url) {
  if (typeof url !== 'string') return '';
  if (/^\/media\/cms\/[a-f0-9]{32}\.webp$/.test(url)) return url;
  try {
    const parsed = new URL(url);
    if (parsed.protocol === 'https:' && parsed.hostname === 'www.datocms-assets.com' && !parsed.username && !parsed.password) return parsed.href;
  } catch { /* No external content outside the CMS. */ }
  return '';
}
function records(info, cms) {
  if (info.id === 'students') return (cms.allStudents || []).map((student) => {
    const name = [localValue(student._allNameLocales, info.locale), localValue(student._allSurnameLocales, info.locale)].filter(Boolean).join(' ');
    const img = safeImage(student.imgsrc?.url);
    return `<article class="cassette-static-article">${img ? `<img loading="lazy" decoding="async" src="${e(img)}" alt="${e(name)}">` : ''}<h2>${e(name)}</h2><p>${e(localValue(student._allDescriptionLocales, info.locale))}</p></article>`;
  }).join('');
  if (info.id === 'feedback') return `<p><a href="https://g.co/kgs/PLv5uRS">Google</a> · <a href="https://yandex.by/maps/org/cassette_studio/87092429214/reviews/">${info.locale === 'ru' ? 'Яндекс' : 'Яндэкс'}</a></p>` + (cms.allFeedbacks || []).map((review) => `<article class="cassette-static-article"><h2>${e(review.name)}</h2><p>${e(review.description)}</p></article>`).join('');
  return '';
}

// A real, visible first-paint preview. The existing SPA replaces it with the
// interactive page at mount; this is not Vue SSR hydration. The copy and links
// come from the same manifest as the interactive components and metadata.
export function renderSnapshot(info, cms = {}) {
  const language = site.locales[info.locale];
  if (info.id === 'home') {
    return `<main class="cassette-static"><section class="cassette-static-hero">${languageLinks(info)}<div class="cassette-static-content">${logo('cassette-static-logo')}<h1>${e(info.h1)}</h1><p>${e(language.tagline)}</p>${actionLinks(info.locale)}${serviceLinks(info.locale)}</div></section><div class="cassette-static-container">${address(info.locale)}${footer(info.locale)}</div></main>`;
  }
  return `<main class="cassette-static"><div class="cassette-static-container">${header(info)}<h1>${e(info.h1)}</h1><p>${e(info.description)}</p>${records(info, cms)}${serviceLinks(info.locale)}${address(info.locale)}${footer(info.locale)}</div></main>`;
}

// Fully static service pages. No Vue runtime or API requests are required to
// read the service, choose a language, call the studio or navigate to booking.
function articleLinks(locale, service) {
  const ids = articleIds.filter(id => !service || site.pages[id].service === service);
  return ids.length ? `<section><h2>${locale === 'ru' ? 'Полезные статьи' : 'Карысныя артыкулы'}</h2>${ids.map(id => `<article><h3><a href="${pagePath(id, locale)}">${e(site.pages[id][locale].h1)}</a></h3><p>${e(site.pages[id][locale].description)}</p></article>`).join('')}</section>` : '';
}
function servicePrices(info, cms) {
  if (info.kind !== 'service') return '';
  const value = pricingFor(cms.allPrices, categoryFor(info.id));
  if (!value || !value.tariffs.length) return '';
  const ru = info.locale === 'ru';
  return `<section class="cassette-static-section"><h2>${e(site.locales[info.locale].prices)}</h2><ul data-pricing-code="${e(categoryFor(info.id))}" data-pricing-locale="${e(info.locale)}">${value.tariffs.map(p => `<li>${e(tariffText(p, value.currency, info.locale))}</li>`).join('')}</ul>${value.subscriptionValidity === 'month' ? `<p>${ru ? 'Абонемент действует месяц.' : 'Абанемент дзейнічае месяц.'}</p>` : ''}<p>${ru ? 'Уточняйте актуальную стоимость при записи.' : 'Удакладняйце актуальны кошт пры запісе.'}</p>${actionLinks(info.locale)}</section>`;
}
function renderChoirSocial(info) {
  const profile = choirSocialFor(info);
  if (!profile) return '';
  return `<section class="cassette-static-section"><h2>${e(profile.heading)}</h2><p>${e(profile.text)}</p><p><a href="${e(profile.href)}" target="_blank" rel="noopener noreferrer">${e(profile.label)}</a></p></section>`;
}
export function renderService(info, cms = {}) {
  const language = site.locales[info.locale];
  const sections = (info.sections || []).map(({ heading, text }) => `<section class="cassette-static-section"><h2>${e(heading)}</h2><p>${e(text)}</p></section>`).join('');
  const questions = (info.faq || []).map(({ q, a }) => `<section><h3>${e(q)}</h3><p>${e(a)}</p></section>`).join('');
  return `<!doctype html>
<html lang="${info.locale}" translate="no" class="notranslate">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#1e1e1e">
<meta name="google" content="notranslate">
<title>${e(info.title)}</title>
${renderSeo(info)}
<link rel="icon" href="/favicon.ico">
<link rel="stylesheet" href="/media/cassette-site.css">
<link rel="stylesheet" href="/css/cassette-banner.css">
<script defer src="/js/cassette-analytics.js"></script>
<script defer src="/js/cassette-integrations.js"></script>
${info.kind === 'service' ? '<script type="module" src="/js/pricing/service-pricing.js"></script>' : ''}
</head>
<body style="margin:0">
<div id="cassette-banners" class="cassette-banner-stack"></div>
<noscript><img width="1" height="1" style="display:none" src="https://www.facebook.com/tr?id=418803059312745&amp;ev=PageView&amp;noscript=1" alt=""></noscript>
<main class="cassette-static"><div class="cassette-static-container">
${header(info)}
<nav class="cassette-static-crumb" aria-label="${e(language.home)}"><a href="${pagePath('home', info.locale)}">${e(site.brand)}</a> / ${e(info.label)}</nav>
<h1>${e(info.h1)}</h1>
<p>${e(info.description)}</p>
${actionLinks(info.locale)}
${sections}
${servicePrices(info, cms)}
${renderChoirSocial(info)}
${info.kind === 'blog' ? articleLinks(info.locale) : ''}
${info.kind === 'article' ? `<p><a href="${pagePath(info.service, info.locale)}">${e(site.pages[info.service][info.locale].h1)}</a></p><p><a href="${pagePath('blog', info.locale)}">${e(site.pages.blog[info.locale].h1)}</a></p>` : ''}
${info.kind === 'service' ? articleLinks(info.locale, info.id) : ''}
<p><a href="${pagePath('home', info.locale)}">${info.locale === 'ru' ? 'Подобрать персональный план занятий' : 'Падабраць персанальны план заняткаў'}</a> · <a href="${pagePath('home', info.locale)}?info=1">${e(language.prices)}</a></p>
${questions ? `<section><h2>${e(language.questions)}</h2>${questions}</section>` : ''}
${address(info.locale)}
<section><h2>${e(language.more)}</h2>${serviceLinks(info.locale, info.id)}</section>
${footer(info.locale)}
</div></main>
</body></html>\n`;
}

export function renderSitemap(pages) {
  return `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${pages.filter((page) => page.indexable).map((page) => `  <url><loc>${e(page.canonical)}</loc></url>`).join('\n')}\n</urlset>\n`;
}

export function renderRobots() {
  return `User-agent: *\nAllow: /\nSitemap: ${site.origin}/sitemap.xml\n`;
}

// Public, read-only discovery: no tool endpoints or private CMS data.
export function renderLlms(pages) {
  const sections = localeCodes.map((locale) => {
    const title = locale === 'ru' ? 'Русский' : 'Беларуская';
    const links = pages.filter((page) => page.locale === locale && page.indexable)
      .map((page) => `- [${page.h1}](${page.canonical}): ${page.description}`);
    return [`## ${title}`, ...links].join('\n');
  });
  return [
    `# ${site.brand} — музычная студыя ў Мінску / музыкальная студия в Минске`,
    '',
    '> Музыкальное обучение в Минске: вокал, гитара, фортепиано, укулеле, скрипка, хор, вокальный ансамбль и UKU BAND. На главной странице — подбор направления, персонального плана и калькулятор ориентировочной стоимости. Сайт на белорусском и русском языках. Актуальные условия и стоимость уточняйте на сайте или у студии.',
    '',
    `Контакты: ${site.phoneLabel}.`,
    '',
    ...sections.flatMap((section) => [section, '']),
    '## Частые вопросы / Частыя пытанні',
    '',
    ...pages.filter(page => page.kind === 'service' && page.indexable).flatMap(page => [
      `### ${page.h1}`,
      ...page.faq.map(({ q, a }) => `- ${q} — ${a}`),
      '',
    ]),
  ].join('\n');
}

export function renderArd() {
  return JSON.stringify({
    entries: [{
      identifier: `urn:air:${new URL(site.origin).hostname}:information:studio-guide`,
      displayName: `${site.brand} — Studio information guide`,
      type: 'text/plain',
      url: site.origin + '/llms.txt',
      description: 'Public, read-only overview and links to the music studio website in Belarusian and Russian. No booking or other callable API.',
      representativeQueries: [
        'Где в Минске заниматься хоровым пением?',
        'Уроки вокала и гитары в Минске',
        'Як запісацца на заняткі ў студыі Cassette?',
        'Where can I find information about Cassette music lessons in Minsk?',
      ],
    }],
  }, null, 2) + '\n';
}
