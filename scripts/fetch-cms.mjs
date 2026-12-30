import { readFileSync } from 'node:fs';
import { mkdir, writeFile, rename } from 'node:fs/promises';
import { validatePricingRecords } from '../src/site/unified-pricing.js';
import { HOMEPAGE_QUERY } from '../src/statics/consts.js';

async function main() {
  const token = (
    process.argv.includes('--stdin')
      ? readFileSync(0, 'utf8')
      : process.env.DATOCMS_API_TOKEN || process.env.VUE_APP_CMS_DATOCMS_API_TOKEN || ''
  ).trim();

  if (!token) throw new Error('Missing CMS token');

  const response = await fetch('https://graphql.datocms.com/', {
    method: 'POST',
    redirect: 'error',
    signal: AbortSignal.timeout(30000),
    headers: {
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      query: HOMEPAGE_QUERY,
      variables: { limit: 50 },
    }),
  });

  console.log('CMS HTTP:', response.status);

  if (!response.ok) throw new Error('CMS HTTP error');

  const result = await response.json();

  if (result.errors?.length || !result.data) {
    throw new Error('CMS GraphQL error');
  }

  const keys = [
    'allServices',
    'allStudents',
    'allTeachers',
    'allFeedbacks',
    'allPrices',
  ];

  for (const key of keys) {
    if (!Array.isArray(result.data[key])) {
      throw new Error('Invalid CMS response');
    }
  }

  if (!validatePricingRecords(result.data.allPrices)) throw new Error('Invalid pricing records');

  const dir = new URL('../src/generated/', import.meta.url);

  await mkdir(dir, { recursive: true });

  await writeFile(
    new URL('cms.json.tmp', dir),
    JSON.stringify(result.data),
    { mode: 0o600 }
  );

  await rename(
    new URL('cms.json.tmp', dir),
    new URL('cms.json', dir)
  );

  console.table(
    keys.map(key => ({
      collection: key,
      records: result.data[key].length,
    }))
  );

  console.log('CMS FETCH: OK');
}

main().catch(() => {
  console.error('CMS FETCH: FAILED');
  process.exitCode = 1;
});
