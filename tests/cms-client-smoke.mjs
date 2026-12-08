import assert from 'node:assert/strict';
import { createCmsClient } from '../src/cms-client.js';

const data = (id) => Object.fromEntries(
  ['allServices', 'allStudents', 'allTeachers', 'allFeedbacks', 'allPrices']
    .map((key) => [key, [{ id }]]),
);
const snapshot = data('snapshot');
const live = data('live');
let calls = 0;
const load = createCmsClient(snapshot, async (url, options) => {
  calls += 1;
  assert.equal(url, '/cms.php');
  assert.equal(options.credentials, 'omit');
  assert.deepEqual(options.headers, { Accept: 'application/json' });
  return { ok: true, json: async () => live };
});
assert.deepEqual(await Promise.all([load(), load(), load()]), [live, live, live]);
assert.equal(calls, 1);
assert.equal(await load(), live);
assert.equal(calls, 1);
for (const fetcher of [
  async () => ({ ok: false }),
  async () => ({ ok: true, json: async () => ({ allPrices: [] }) }),
  async () => ({ ok: true, json: async () => { throw new Error('bad json'); } }),
  async () => { throw new Error('offline'); },
]) {
  assert.equal(await createCmsClient(snapshot, fetcher)(), snapshot);
}
assert.equal(await createCmsClient(snapshot, (url, { signal }) => new Promise((resolve, reject) => {
  signal.addEventListener('abort', () => reject(new Error('aborted')), { once: true });
}), 10)(), snapshot);
console.log('CMS CLIENT SMOKE: OK (deduplication, live data, fallback, timeout)');
