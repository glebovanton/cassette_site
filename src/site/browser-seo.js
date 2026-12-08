import { pageInfo, headTags, structuredData, defaultLocale } from './pages.js';

export function applyPageSeo(route, doc = globalThis.document) {
  if (!doc) return;
  const { pageId, locale = defaultLocale } = route.meta || {};
  const info = pageId ? pageInfo(pageId, locale) : null;
  doc.documentElement.lang = locale;
  doc.documentElement.setAttribute('translate', 'no');
  doc.documentElement.classList.add('notranslate');
  doc.title = info?.title || '404 | Cassette';
  doc.head.querySelectorAll('[data-cassette-seo], meta[name="description"]').forEach((el) => el.remove());
  const tags = info ? headTags(info) : [['meta', { name: 'robots', content: 'noindex, follow' }]];
  tags.forEach(([tagName, attrs]) => {
    const tag = doc.createElement(tagName);
    tag.setAttribute('data-cassette-seo', '');
    Object.entries(attrs).forEach(([name, value]) => tag.setAttribute(name, value));
    doc.head.appendChild(tag);
  });
  if (info) {
    const schema = doc.createElement('script');
    schema.type = 'application/ld+json';
    schema.setAttribute('data-cassette-seo', '');
    schema.textContent = JSON.stringify(structuredData(info));
    doc.head.appendChild(schema);
  }
}
