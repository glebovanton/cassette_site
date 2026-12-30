import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import vm from 'node:vm';

const source = await readFile(new URL('../public/js/cassette-analytics.js', import.meta.url), 'utf8');
const KEY = 'cassette.analytics.v1';
const DISABLE = 'ga-disable-G-ZDVFKE14K3';
const ORIGIN = 'https://cassette.by';
let tests = 0;
function browser({ path = '/', lang = 'be', origin = ORIGIN, spa = false, ready = false, stored = null, storageBlocked = false, mode = 'opt-in' } = {}) {
  const listeners = new Map();
  const docListeners = new Map();
  const storage = new Map();
  const cookies = new Map([['_ga', 'old'], ['necessary', 'keep']]);
  if (stored) storage.set(KEY, JSON.stringify(stored));
  function node(tag) {
    return {
      tag, children: [], attrs: {}, hidden: false,
      append(...children) { this.children.push(...children); },
      appendChild(child) { this.children.push(child); return child; },
      setAttribute(k, v) { this.attrs[k] = v; },
      addEventListener(type, cb) { this[type] = cb; },
      focus() { this.focused = true; },
    };
  }
  let page = ORIGIN + path;
  const root = node('html');
  root.lang = lang;
  root.dataset = ready ? { cassetteRouteReady: 'true' } : {};
  root.hasAttribute = (name) => spa && name === 'data-cassette-spa';
  const stack = node('div');
  const doc = {
    documentElement: root, head: node('head'), title: 'Cassette', referrer: 'https://search.example/private?q=private',
    createElement: node, createTextNode: (text) => ({ nodeValue: text }),
    getElementById: () => stack,
    querySelector: () => page ? { href: page } : null,
    addEventListener: (type, cb) => docListeners.set(type, cb),
    get cookie() { return [...cookies].map(([k, v]) => `${k}=${v}`).join('; '); },
    set cookie(value) { if (value.includes('Max-Age=0')) cookies.delete(value.split('=')[0]); },
  };
  const w = {
    location: { origin },
    localStorage: {
      getItem: (key) => { if (storageBlocked) throw Error('blocked'); return storage.get(key) || null; },
      setItem: (key, value) => { if (storageBlocked) throw Error('blocked'); storage.set(key, value); },
    },
    addEventListener: (type, cb) => listeners.set(type, cb),
  };
  const code = source.replace(
    /const DEFAULT_MODE = '(opt-in|opt-out)';/,
    `const DEFAULT_MODE = '${mode}';`
  );
  const run = () => vm.runInNewContext(code, { window: w, document: doc, URL, Date });
  run();
  const [panel, settings] = stack.children;
  const [yes, no] = panel.children[1].children;
  const commands = () => (w.dataLayer || []).map((args) => Array.from(args));
  const events = (name) => commands().filter((args) => args[0] === 'event' && (!name || args[1] === name));
  const scripts = () => doc.head.children.filter((child) => child.tag === 'script');
  const route = (next, newLang = lang) => {
    page = next === null ? null : ORIGIN + next;
    root.lang = newLang;
    root.dataset.cassetteRouteReady = 'true';
    doc.title = newLang === 'ru' ? 'Cassette RU' : 'Cassette BE';
    listeners.get('cassette:route-ready')();
  };
  const click = (href) => docListeners.get('click')({ target: { closest: () => ({ getAttribute: () => href }) } });
  const saved = () => JSON.parse(storage.get(KEY) || 'null');
  const externalDecision = (decision) => {
    if (decision) storage.set(KEY, JSON.stringify({ choice: decision, at: Date.now() })); else storage.delete(KEY);
    listeners.get('storage')({ key: KEY });
  };
  return { w, panel, settings, yes, no, events, scripts, commands, route, click, saved, cookies, externalDecision, run, restore: () => listeners.get('pageshow')({ persisted: true }) };
}
const b = browser();
assert.equal(b.panel.hidden, false);
assert.equal(b.yes.textContent, 'Так');
assert.equal(b.no.textContent, 'Не');
assert.equal(b.scripts().length, 0);
assert.equal(b.events().length, 0);
assert.equal(b.w[DISABLE], true);
assert.equal(b.commands()[0][2].analytics_storage, 'denied');
assert.equal(b.cookies.has('_ga'), false);
assert.equal(b.cookies.get('necessary'), 'keep');
++tests;
b.yes.click();
assert.equal(b.saved().choice, 'granted');
assert.equal(b.panel.hidden, true);
assert.equal(b.scripts().length, 1);
assert.equal(b.w[DISABLE], false);
assert.equal(b.events('page_view').length, 1);
assert.equal(b.events('page_view')[0][2].page_referrer, 'https://search.example/');
const config = b.commands().find((args) => args[0] === 'config');
assert.equal(config[1], 'G-ZDVFKE14K3');
assert.equal(config[2].send_page_view, false);
assert.equal(config[2].allow_google_signals, false);
assert.ok(b.commands().filter((args) => args[0] === 'consent').every((args) => args[2].ad_storage === 'denied' && args[2].ad_user_data === 'denied' && args[2].ad_personalization === 'denied'));
++tests;
b.route('/');
b.route('/?contact=1');
b.route('/#section');
assert.equal(b.events('page_view').length, 1);
b.route('/ru/', 'ru');
assert.equal(b.events('page_view').length, 2);
assert.equal(b.events('page_view')[1][2].page_referrer, ORIGIN + '/');
assert.equal(b.settings.textContent, 'Настройки cookie');
++tests;
for (const url of ['tel:+375291111111', 'callto:123456', 'https://t.me/+375291111111', 'viber://chat?number=123456', 'https://www.instagram.com/user/', 'https://vk.com/user', 'https://instagram.com.evil.example/user', 'https://www.tiktok.com/@cassette.choir', 'https://vm.tiktok.com/example', 'https://tiktok.com.evil.example/user']) b.click(url);
b.w.CassetteAnalytics.lead();
assert.equal(b.events('click_phone').length, 2);
assert.equal(b.events('click_messenger').length, 2);
assert.equal(b.events('click_social').length, 4);
assert.equal(b.events('click_social').filter(args => args[2].platform === 'tiktok').length, 2);
assert.equal(b.events('generate_lead').length, 1);
assert.ok(!JSON.stringify(b.events()).match(/375291111111|123456|evil\.example|\/private|\?contact=/));
++tests;
b.cookies.set('_ga_ZDVFKE14K3', 'abc');
b.settings.click();
assert.equal(b.panel.hidden, false);
b.no.click();
assert.equal(b.saved().choice, 'denied');
assert.equal(b.w[DISABLE], true);
assert.equal(b.cookies.has('_ga_ZDVFKE14K3'), false);
const before = b.events().length;
b.w.CassetteAnalytics.lead();
b.click('tel:1234567');
b.click('https://www.tiktok.com/@cassette.choir');
b.route('/ru/vocal/', 'ru');
assert.equal(b.events().length, before);
b.settings.click();
b.yes.click();
assert.equal(b.scripts().length, 1);
assert.equal(b.events('page_view').length, 3);
++tests;
const denied = browser({ stored: { choice: 'denied', at: Date.now() } });
assert.equal(denied.panel.hidden, true);
assert.equal(denied.scripts().length, 0);
assert.equal(denied.events().length, 0);
++tests;
const granted = browser({ path: '/ru/choir/', lang: 'ru', stored: { choice: 'granted', at: Date.now() } });
assert.equal(granted.panel.hidden, true);
assert.equal(granted.scripts().length, 1);
assert.equal(granted.events('page_view')[0][2].page_location, ORIGIN + '/ru/choir/');
granted.click('https://www.tiktok.com/@cassette.choir');
assert.equal(granted.events('click_social')[0][2].page_location, ORIGIN + '/ru/choir/');
granted.run(); // Loading the script twice must not duplicate listeners or tags.
assert.equal(granted.scripts().length, 1);
assert.equal(granted.events('page_view').length, 1);
++tests;
const pending = browser({ spa: true, stored: { choice: 'granted', at: Date.now() } });
assert.equal(pending.scripts().length, 0);
pending.route('/ru/students/', 'ru');
assert.equal(pending.scripts().length, 1);
assert.equal(pending.events('page_view').length, 1);
pending.route(null);
pending.w.CassetteAnalytics.lead();
assert.equal(pending.events('generate_lead').length, 0);
++tests;
const ready = browser({ spa: true, ready: true, stored: { choice: 'granted', at: Date.now() } });
assert.equal(ready.events('page_view').length, 1);
++tests;
const local = browser({ origin: 'http://127.0.0.1:9000' });
local.yes.click();
local.route('/ru/');
local.w.CassetteAnalytics.lead();
assert.equal(local.scripts().length, 0);
assert.equal(local.commands().length, 0);
++tests;
const blocked = browser({ storageBlocked: true });
blocked.yes.click();
assert.equal(blocked.events('page_view').length, 1);
blocked.settings.click();
blocked.no.click();
assert.equal(blocked.w[DISABLE], true);
++tests;
const expired = browser({ stored: { choice: 'granted', at: Date.now() - 181 * 24 * 60 * 60 * 1000 } });
assert.equal(expired.panel.hidden, false);
assert.equal(expired.events().length, 0);
++tests;
const crossTab = browser({ stored: { choice: 'granted', at: Date.now() } });
crossTab.externalDecision('denied');
assert.equal(crossTab.w[DISABLE], true);
crossTab.externalDecision('granted');
assert.equal(crossTab.w[DISABLE], false);
assert.equal(crossTab.scripts().length, 1);
++tests;
const restored = browser({ stored: { choice: 'granted', at: Date.now() } });
restored.restore();
assert.equal(restored.events('page_view').length, 2);
assert.equal(restored.scripts().length, 1);
++tests;
const optOut = browser({ mode: 'opt-out' });
assert.equal(optOut.panel.hidden, false);
assert.equal(optOut.events('page_view').length, 1);
assert.equal(optOut.saved(), null);
optOut.yes.click();
assert.equal(optOut.events('page_view').length, 1);
optOut.settings.click();
optOut.no.click();
assert.equal(optOut.w[DISABLE], true);
assert.equal(browser({ mode: 'opt-out', stored: { choice: 'denied', at: Date.now() } }).scripts().length, 0);
++tests;
console.log(`ANALYTICS SMOKE: OK (${tests} scenarios; consent, SPA/static, deduplication, event allowlist, privacy, opt-out option)`);
