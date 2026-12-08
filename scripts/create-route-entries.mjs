import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { pagePaths } from '../src/router/history-compat.js';

// A production SPA has a finite set of public pages. Real index files avoid
// changing Apache/Passenger configuration or using a catch-all HTTP rewrite.
export async function createRouteEntries(dist = resolve('dist/spa')) {
  const root = await readFile(join(dist, 'index.html'), 'utf8');
  const html = root.replace(/<link\b[^>]*\bdata-cassette-hero-preload\b[^>]*>/gi, '');
  // Vite can emit unquoted HTML attributes. Require root-relative URLs for
  // local scripts, stylesheets, favicon and image resources on deep links.
  for (const tag of html.matchAll(/<(?:script|link|img)\b[^>]*>/gi)) {
    const match = tag[0].match(/\b(?:src|href)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))/i);
    if (!match) continue;
    const url = match[1] ?? match[2] ?? match[3];
    if (!/^(?:\/|https?:|data:)/i.test(url)) throw new Error('Relative resource in SPA entry');
  }
  for (const route of Object.values(pagePaths)) {
    const dir = join(dist, route.slice(1, -1));
    await mkdir(dir, { recursive: true });
    await writeFile(join(dir, 'index.html'), html);
  }
  console.log(`SPA ROUTE ENTRIES: OK (${Object.keys(pagePaths).length})`);
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  await createRouteEntries(process.argv[2] ? resolve(process.argv[2]) : undefined);
}
