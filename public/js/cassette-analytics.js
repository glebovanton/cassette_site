/* One GA4 runtime for Vue routes and standalone static pages. */
(function () {
  'use strict';
  const w = window;
  const d = document;
  if (w.CassetteAnalytics) return;

  const ID = 'G-ZDVFKE14K3';
  const ORIGIN = 'https://cassette.by';
  const KEY = 'cassette.analytics.v1';
  const MAX_AGE = 180 * 24 * 60 * 60 * 1000;
  // Use opt-out only if the site operator has established a lawful basis
  // for default-on analytics in every applicable jurisdiction.
  const DEFAULT_MODE = 'opt-out';
  const production = w.location.origin === ORIGIN;
  const disableKey = 'ga-disable-' + ID;
  const texts = {
    ru: {
      ask: 'Разрешите Google Analytics собирать статистику посещений с помощью аналитических cookie? Данные о посещениях могут передаваться Google за пределы Беларуси. Отказ не ограничивает работу сайта.',
      notice: 'Google Analytics собирает статистику посещений с помощью аналитических cookie. Данные могут передаваться Google за пределы Беларуси. Вы можете отключить аналитику, нажав «Нет».',
      policy: 'Политика конфиденциальности', settings: 'Настройки cookie', yes: 'Да', no: 'Нет', label: 'Аналитические cookie Google Analytics',
    },
    be: {
      ask: 'Дазволіце Google Analytics збіраць статыстыку наведванняў з дапамогай аналітычных cookie? Даныя пра наведванні могуць перадавацца Google за межы Беларусі. Адмова не абмяжоўвае працу сайта.',
      notice: 'Google Analytics збірае статыстыку наведванняў з дапамогай аналітычных cookie. Даныя могуць перадавацца Google за межы Беларусі. Вы можаце адключыць аналітыку, націснуўшы «Не».',
      policy: 'Палітыка прыватнасці', settings: 'Налады cookie', yes: 'Так', no: 'Не', label: 'Аналітычныя cookie Google Analytics',
    },
  };
  function readDecision() {
    try {
      const record = JSON.parse(w.localStorage.getItem(KEY));
      if (record && ['granted', 'denied'].includes(record.choice) && Number.isFinite(record.at)
          && record.at <= Date.now() && Date.now() - record.at < MAX_AGE) return record.choice;
    } catch { /* Storage is optional. */ }
    return null;
  }
  let choice = readDecision();
  let opened = choice === null;
  let initialized = false;
  let lastLocation = '';
  let context = null;
  const allowed = () => choice === 'granted' || (choice === null && DEFAULT_MODE === 'opt-out');
  const consent = (granted) => ({
    analytics_storage: granted ? 'granted' : 'denied',
    ad_storage: 'denied', ad_user_data: 'denied', ad_personalization: 'denied',
  });
  function tag(...args) {
    // Never let an analytics failure interfere with site navigation or forms.
    try { w.gtag(...args); } catch { /* Analytics is optional. */ }
  }
  if (production) {
    w[disableKey] = !allowed();
    w.dataLayer = w.dataLayer || [];
    w.gtag = w.gtag || function () { w.dataLayer.push(arguments); };
    tag('consent', 'default', consent(DEFAULT_MODE === 'opt-out' && choice !== 'denied'));
  }

  // Known generated routes have a canonical link. Never pass arbitrary URL
  // queries, fragments, form values or outbound link URLs to GA4.
  function canonical() {
    try {
      const value = new URL(d.querySelector('link[rel="canonical"]')?.href || '');
      if (value.origin === ORIGIN) return ORIGIN + value.pathname;
    } catch { /* No canonical page, e.g. 404. */ }
    return '';
  }
  function initialReferrer() {
    try {
      const ref = new URL(d.referrer);
      if (!['http:', 'https:'].includes(ref.protocol)) return '';
      return ref.origin + '/';
    } catch { return ''; }
  }
  function start() {
    if (!production || !allowed() || !context || initialized) return;
    initialized = true;
    w[disableKey] = false;
    tag('consent', 'update', consent(true));
    tag('js', new Date());
    tag('config', ID, {
      send_page_view: false,
      allow_google_signals: false,
      allow_ad_personalization_signals: false,
      cookie_domain: 'cassette.by',
      cookie_flags: 'SameSite=Lax;Secure',
      cookie_expires: MAX_AGE / 1000,
      cookie_update: false,
      ...context,
    });
    const gaScript = d.createElement('script');
    gaScript.async = true;
    gaScript.src = 'https://www.googletagmanager.com/gtag/js?id=' + ID;
    gaScript.setAttribute('data-cassette-ga4', '');
    d.head.appendChild(gaScript);
  }
  function pageView() {
    if (d.documentElement.hasAttribute('data-cassette-spa')
        && d.documentElement.dataset.cassetteRouteReady !== 'true') return;
    const location = canonical();
    if (!location) { context = null; lastLocation = ''; return; }
    if (context?.page_location !== location) {
      context = {
        page_location: location,
        page_title: d.title,
        page_referrer: context?.page_location || initialReferrer(),
      };
    }
    if (!production || !allowed()) return;
    start();
    if (!initialized || lastLocation === location) return;
    lastLocation = location;
    tag('set', context);
    tag('event', 'page_view', { ...context, send_to: ID });
  }
  function track(name, parameters) {
    if (!production || !allowed() || !context) return;
    pageView();
    if (initialized) tag('event', name, { ...context, ...parameters, send_to: ID });
  }
  function clearCookies() {
    try {
      for (const pair of d.cookie.split(';')) {
        const name = pair.split('=')[0].trim();
        if (name !== '_ga' && !name.startsWith('_ga_')) continue;
        for (const domain of ['', '; Domain=cassette.by', '; Domain=.cassette.by']) {
          d.cookie = name + '=; Max-Age=0; Path=/; Secure; SameSite=Lax' + domain;
        }
      }
    } catch { /* Browser may block cookie access. */ }
  }
  function applyDecision(next) {
    choice = next;
    if (production) {
      if (allowed()) {
        w[disableKey] = false;
        if (initialized) tag('consent', 'update', consent(true));
        pageView();
      } else {
        w[disableKey] = true;
        if (initialized) tag('consent', 'update', consent(false));
        clearCookies();
        lastLocation = '';
      }
    }
    updateBanner();
  }
  function select(next) {
    try { w.localStorage.setItem(KEY, JSON.stringify({ choice: next, at: Date.now() })); } catch { /* Keep in-memory choice. */ }
    opened = false;
    applyDecision(next);
    settings.focus({ preventScroll: true });
  }
  function identifyLink(href) {
    if (/^(tel|callto):/i.test(href)) return ['click_phone', {}];
    const scheme = href.match(/^(viber|tg|whatsapp):/i)?.[1]?.toLowerCase();
    if (scheme) return ['click_messenger', { platform: scheme === 'tg' ? 'telegram' : scheme }];
    try {
      const link = new URL(href, w.location.origin);
      if (!['http:', 'https:'].includes(link.protocol)) return null;
      const host = link.hostname.toLowerCase();
      const matches = (domain) => host === domain || host.endsWith('.' + domain);
      if (matches('t.me') || matches('telegram.me')) return ['click_messenger', { platform: 'telegram' }];
      if (matches('wa.me') || matches('whatsapp.com')) return ['click_messenger', { platform: 'whatsapp' }];
      for (const [domain, platform] of [['instagram.com', 'instagram'], ['facebook.com', 'facebook'], ['vk.com', 'vk'], ['tiktok.com', 'tiktok']]) {
        if (matches(domain)) return ['click_social', { platform }];
      }
    } catch { /* Invalid links are ignored. */ }
    return null;
  }
  function element(tagName, className) {
    const node = d.createElement(tagName);
    node.className = className;
    return node;
  }
  const stack = d.getElementById('cassette-banners');
  if (!stack) return;
  const panel = element('section', 'cassette-banner cassette-banner--consent');
  const paragraph = element('p', 'cassette-banner__text');
  const message = d.createTextNode('');
  const policy = element('a', 'cassette-banner__link');
  policy.href = '/privacy_policy_ooo.html';
  policy.target = '_blank';
  policy.rel = 'noopener noreferrer';
  paragraph.append(message, d.createTextNode(' '), policy);
  const actions = element('div', 'cassette-banner__actions');
  const yes = element('button', 'cassette-banner__button');
  const no = element('button', 'cassette-banner__button');
  const settings = element('button', 'cassette-cookie-settings');
  yes.type = no.type = settings.type = 'button';
  actions.append(yes, no);
  panel.append(paragraph, actions);
  stack.append(panel, settings);
  yes.addEventListener('click', () => select('granted'));
  no.addEventListener('click', () => select('denied'));
  settings.addEventListener('click', () => {
    opened = true;
    updateBanner();
    yes.focus({ preventScroll: true });
  });
  function updateBanner() {
    const t = texts[d.documentElement.lang === 'ru' ? 'ru' : 'be'];
    message.nodeValue = DEFAULT_MODE === 'opt-out' ? t.notice : t.ask;
    policy.textContent = t.policy;
    panel.setAttribute('aria-label', t.label);
    yes.textContent = t.yes;
    no.textContent = t.no;
    settings.textContent = t.settings;
    panel.hidden = !opened;
    settings.hidden = opened;
  }
  w.CassetteAnalytics = Object.freeze({ lead: () => track('generate_lead', {}) });
  d.addEventListener('click', (event) => {
    const link = event.target?.closest?.('a[href]');
    if (!link) return;
    const result = identifyLink(link.getAttribute('href') || '');
    if (result) track(...result);
  }, true);
  w.addEventListener('cassette:route-ready', () => { updateBanner(); pageView(); });
  w.addEventListener('storage', (event) => {
    if (event.key !== KEY && event.key !== null) return;
    const next = readDecision();
    opened = next === null;
    applyDecision(next);
  });
  // A restored document can have missed a choice made in another tab.
  w.addEventListener('pageshow', (event) => {
    if (!event.persisted) return;
    const next = readDecision();
    opened = next === null;
    lastLocation = '';
    context = null;
    applyDecision(next);
  });
  // A new document must respect a previous refusal, including stale cookies.
  if (production && !allowed()) clearCookies();
  updateBanner();
  pageView();
}());
