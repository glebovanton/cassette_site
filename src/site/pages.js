import { choirSocialFor } from './socials.js';
import { questionsFor } from './music-questions.js';
import site from './pages.json' with { type: 'json' };

export { site };
export const localeCodes = Object.keys(site.locales);
export const pageIds = Object.keys(site.pages);
export const serviceIds = pageIds.filter((id) => site.pages[id].kind === 'service');
export const articleIds = pageIds.filter((id) => site.pages[id].kind === 'article');
export const spaIds = pageIds.filter((id) => site.pages[id].kind === 'spa');
export const defaultLocale = 'be';

export function pagePath(id, locale = defaultLocale) {
  const page = site.pages[id];
  const language = site.locales[locale];
  if (!page || !language) throw new Error('Unknown page or language');
  return `${language.prefix}/${page.slug ? `${page.slug}/` : ''}`;
}

export function pageInfo(id, locale = defaultLocale) {
  const page = site.pages[id];
  const path = pagePath(id, locale);
  return {
    id,
    locale,
    path,
    kind: page.kind,
    service: page.service,
    ...page[locale],
    ...(page.kind === 'service' ? { faq: [...page[locale].faq, ...questionsFor(id, locale, {}).filter((_, index) => id !== 'choir' || index !== 3).map(([q, a]) => ({ q, a }))] } : {}),
    canonical: site.origin + pagePath(id, page.sharedCanonical ? defaultLocale : locale),
    noindex: Boolean(page.noindex),
    indexable: !page.noindex && (!page.sharedCanonical || locale === defaultLocale),
    alternates: page.noindex || page.sharedCanonical ? [] : [
      ...localeCodes.map((code) => ({ code, href: site.origin + pagePath(id, code) })),
      { code: 'x-default', href: site.origin + pagePath(id) },
    ],
  };
}

export function allPages() {
  return pageIds.flatMap((id) => localeCodes.map((locale) => pageInfo(id, locale)));
}

export function headTags(info) {
  const tags = [
    ['meta', { name: 'description', content: info.description }],
    ['meta', { name: 'robots', content: info.noindex ? 'noindex, follow' : 'index, follow' }],
    ['link', { rel: 'canonical', href: info.canonical }],
    ['link', { rel: 'ard', href: site.origin + '/.well-known/ard.json' }],
    ...info.alternates.map(({ code, href }) => ['link', { rel: 'alternate', hreflang: code, href }]),
    ['meta', { property: 'og:type', content: info.kind === 'article' ? 'article' : 'website' }],
    ['meta', { property: 'og:site_name', content: site.brand }],
    ['meta', { property: 'og:title', content: info.title }],
    ['meta', { property: 'og:description', content: info.description }],
    ['meta', { property: 'og:url', content: info.canonical }],
    ['meta', { property: 'og:locale', content: site.locales[info.locale].og }],
    ['meta', { property: 'og:image', content: site.origin + (info.socialImage || site.socialImage) }],
    ['meta', { property: 'og:image:width', content: '1200' }],
    ['meta', { property: 'og:image:height', content: '630' }],
    ['meta', { property: 'og:image:type', content: 'image/jpeg' }],
    ['meta', { property: 'og:image:alt', content: info.h1 }],
    ...localeCodes.filter(code => code !== info.locale && info.alternates.length).map(code => ['meta', { property: 'og:locale:alternate', content: site.locales[code].og }]),
    ['meta', { name: 'twitter:image:alt', content: info.h1 }],
    ['meta', { name: 'twitter:card', content: 'summary_large_image' }],
    ['meta', { name: 'twitter:title', content: info.title }],
    ['meta', { name: 'twitter:description', content: info.description }],
    ['meta', { name: 'twitter:image', content: site.origin + (info.socialImage || site.socialImage) }],
  ];
  return tags;
}

export function structuredData(info) {
  const business = {
    '@type': 'LocalBusiness',
    '@id': `${site.origin}/#studio`,
    name: site.brand,
    alternateName: 'Cassette Studio',
    url: site.origin + '/',
    telephone: site.telephone,
    image: site.origin + site.socialImage,
    address: {
      '@type': 'PostalAddress',
      ...site.postalAddress,
    },
    openingHours: site.openingHours,
    sameAs: site.sameAs,
  };
  const webPage = {
    '@type': 'WebPage',
    '@id': `${site.origin + info.path}#webpage`,
    name: info.title,
    description: info.description,
    url: site.origin + info.path,
    inLanguage: info.locale,
    isPartOf: { '@id': `${site.origin}/#website` },
    about: { '@id': business['@id'] },
    publisher: { '@id': business['@id'] },
  };
  const choirProfile = choirSocialFor(info);
  if (choirProfile) webPage.relatedLink = choirProfile.href;
  const graph = [business, { '@type': 'WebSite', '@id': `${site.origin}/#website`, url: site.origin + '/', name: site.brand, alternateName: 'Cassette Studio', publisher: { '@id': business['@id'] } }, webPage];
  if (info.kind === 'service') {
    const service = { '@type': 'Service', '@id': `${info.canonical}#service`, name: info.h1, description: info.description, provider: { '@id': business['@id'] }, areaServed: { '@type': 'City', name: site.postalAddress.addressLocality }, url: info.canonical };
    webPage.mainEntity = { '@id': service['@id'] };
    graph.push(service);
    graph.push({ '@type': 'BreadcrumbList', itemListElement: [
      { '@type': 'ListItem', position: 1, name: site.brand, item: site.origin + pagePath('home', info.locale) },
      { '@type': 'ListItem', position: 2, name: info.h1, item: info.canonical },
    ] });
  }
  if (info.kind === 'article') {
    const article = { '@type': 'Article', '@id': `${info.canonical}#article`, headline: info.h1, description: info.description, inLanguage: info.locale, image: site.origin + (info.socialImage || site.socialImage), mainEntityOfPage: { '@id': webPage['@id'] }, publisher: { '@id': business['@id'] } };
    webPage.mainEntity = { '@id': article['@id'] };
    graph.push(article);
  }
  return { '@context': 'https://schema.org', '@graph': graph };
}

export function localizedPath(id, language) {
  return pagePath(id, language === 'Ru' ? 'ru' : 'be');
}
