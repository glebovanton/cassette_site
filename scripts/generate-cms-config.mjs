import { writeFile, rename, rm } from 'node:fs/promises';
import { randomBytes } from 'node:crypto';
import { dirname, basename, join } from 'node:path';
import { HOMEPAGE_QUERY } from '../src/statics/consts.js';

async function main() {
  const path = process.argv[2];
  const token = (process.env.DATOCMS_API_TOKEN || '').trim();
  if (!path || !/^[\x21-\x7e]{1,2048}$/.test(token)) throw new Error('Invalid CMS configuration');
  const temp = join(dirname(path), `.${basename(path)}.${randomBytes(8).toString('hex')}.tmp`);
  try {
    await writeFile(temp, JSON.stringify({ token, query: HOMEPAGE_QUERY }), { mode: 0o600, flag: 'wx' });
    await rename(temp, path);
  } finally {
    await rm(temp, { force: true });
  }
  console.log('CMS CONFIG: OK');
}

main().catch(() => {
  console.error('CMS CONFIG: FAILED');
  process.exitCode = 1;
});
