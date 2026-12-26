import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';
import './music-quiz.mjs';
import { allPages, pagePath } from '../src/site/pages.js';
import { renderService, renderSnapshot } from '../scripts/render-site.mjs';
import { makePlan } from '../src/site/music-plan.js';
import { selectedLanguage } from '../src/store/StoreCassette/getters.js';

// Check the actual shared form and all localized static booking entry points.
const read = (file) => readFileSync(new URL(`../${file}`, import.meta.url), 'utf8');
const component = read('src/components/CassetteForm.vue');
assert.match(component, /<q-form[\s\S]*?@submit\.prevent="onSubmit"/);
assert.match(read('src/components/PageRight.vue'), /<CassetteForm\b/);
assert.match(read('src/pages/IndexPage.vue'), /<PageRight\b/);
assert.match(read('src/pages/IndexPage.vue'), /route\.query\.contact === '1'/);
const formFiles = [];
function scan(dir) {
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) scan(path);
    else if (entry.name.endsWith('.vue') && /<(?:q-form|form)\b/i.test(readFileSync(path, 'utf8'))) formFiles.push(entry.name);
  }
}
scan(fileURLToPath(new URL('../src', import.meta.url)));
assert.deepEqual(formFiles.sort(), ['CassetteForm.vue'], 'New forms must be included in delivery tests');
for (const info of allPages()) {
  const html = info.kind === 'service' ? renderService(info) : renderSnapshot(info);
  assert.ok(html.includes(`href="${pagePath('home', info.locale)}?contact=1"`), info.path);
}

// Execute the actual Vue setup script with mock Vue/Quasar/Axios adapters.
// This is an offline component logic test, not a browser or a real submission.
const script = component.match(/<script setup>([\s\S]*?)<\/script>/)[1].replace(/^import .*;\s*$/gm, '');
function harness(localeIndex, response, calculatorSummary = '') {
  const posts = [], notices = [], leads = [], events = [];
  const state = vm.runInNewContext(`${script}\n;({ name, phone, message, submitting, onSubmit })`, {
    defineProps: () => ({ calculatorSummary }),
    defineEmits: () => (...args) => events.push(args),
    ref: (value) => ({ value }),
    computed: (fn) => ({ get value() { return fn(); } }),
    nextTick: async () => {},
    useStore: () => ({ getters: { 'StoreCassette/selectedLanguage': selectedLanguage({ selectedLanguageIndex: localeIndex }) } }),
    useQuasar: () => ({ notify: (notice) => notices.push(notice) }),
    axios: { post: async (...args) => { posts.push(args); return response(); } },
    URLSearchParams,
    window: { CassetteAnalytics: { lead: (...args) => leads.push(args) } },
  });
  state.name.value = ' Test & Name ';
  state.phone.value = ' +375 (29) 000-00-00 ';
  state.message.value = ' Тэст / Тест + & <b> ';
  return { state, posts, notices, leads, events };
}
for (const index of [0, 1]) {
  const ok = harness(index, async () => ({ data: { ok: true, code: 'accepted' } }));
  await ok.state.onSubmit();
  assert.equal(ok.posts.length, 1);
  const [url, body, options] = ok.posts[0];
  assert.equal(url, '/sendmail.php');
  assert.deepEqual(Object.fromEntries(body), { name: 'Test & Name', phone: '+375 (29) 000-00-00', message: 'Тэст / Тест + & <b>' });
  assert.equal(options.timeout, 15000);
  assert.equal(options.headers['Content-Type'], 'application/x-www-form-urlencoded;charset=UTF-8');
  assert.equal(ok.state.phone.value, null);
  assert.equal(ok.notices[0].type, 'positive');
  assert.equal(ok.notices[0].message, index === 0 ? 'Отправлено' : 'Адпраўлена');
  assert.deepEqual(ok.leads, [[]], 'No customer data in analytics');
  const locale = index === 0 ? 'ru' : 'be';
  const { summary } = makePlan({ direction: 'guitar', goal: 'song', level: 'amateur', frequency: 2 }, locale, 3);
  const quiz = harness(index, async () => ({ data: { ok: true } }), summary);
  await quiz.state.onSubmit();
  assert.equal(quiz.posts[0][0], '/sendmail.php');
  assert.equal(quiz.posts[0][1].get('message'), summary + '\nТэст / Тест + & <b>');
  assert.deepEqual(quiz.leads, [[]]);
  assert.deepEqual(quiz.events, [['submitted']]);
  for (const status of [422, 429, 503]) {
    const fail = harness(index, async () => { throw { response: { status } }; });
    await fail.state.onSubmit();
    assert.equal(fail.posts.length, 1);
    assert.equal(fail.notices[0].type, 'negative');
    assert.equal(fail.leads.length, 0);
    assert.deepEqual(fail.events, []);
    assert.equal(fail.state.phone.value, ' +375 (29) 000-00-00 ');
    assert.equal(fail.state.submitting.value, false);
  }
  const rejected = harness(index, async () => ({ data: { ok: false } }));
  await rejected.state.onSubmit();
  assert.equal(rejected.notices[0].type, 'negative');
  assert.equal(rejected.leads.length, 0);
  const invalid = harness(index, async () => { throw Error('Must not send'); });
  invalid.state.phone.value = 'not-a-phone';
  await invalid.state.onSubmit();
  assert.equal(invalid.posts.length, 0);
  assert.equal(invalid.notices[0].type, 'negative');
  const concurrent = harness(index, async () => ({ data: { ok: true } }));
  await Promise.all([concurrent.state.onSubmit(), concurrent.state.onSubmit()]);
  assert.equal(concurrent.posts.length, 1, 'Duplicate submit blocked');
}
console.log(`FORM SMOKE: OK (${allPages().length} localized booking entries, shared RU/BE form logic and error states)`);
