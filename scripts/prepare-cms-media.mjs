import { createHash } from 'node:crypto';
import { mkdir, writeFile } from 'node:fs/promises';
import { join } from 'node:path';

const MAX_BYTES = 2 * 1024 * 1024;
const widths = { allTeachers: 640, allStudents: 960, allFeedbacks: 320 };

export function optimizedUrl(source, width) {
  let url;
  try { url = new URL(source); } catch { return null; }
  if (url.protocol !== 'https:' || url.host !== 'www.datocms-assets.com'
    || url.username || url.password || !/^\/27243\/[^/]+\.(?:jpe?g|png|webp)$/i.test(url.pathname)
    || url.search || url.hash) return null;
  url.search = new URLSearchParams({ w: String(width), fit: 'max', fm: 'webp', q: '82', 'skip-default-optimizations': 'true' });
  return url.href;
}

async function readWebp(response) {
  if (!response.ok || response.headers.get('content-type')?.split(';')[0] !== 'image/webp'
    || Number(response.headers.get('content-length')) > MAX_BYTES || !response.body) throw new Error('Invalid image');
  const reader = response.body.getReader();
  const chunks = [];
  let size = 0;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      size += value.byteLength;
      if (size > MAX_BYTES) throw new Error('Image too large');
      chunks.push(Buffer.from(value));
    }
  } finally { await reader.cancel().catch(() => {}); }
  const data = Buffer.concat(chunks);
  if (data.length < 20 || data.toString('ascii', 0, 4) !== 'RIFF' || data.toString('ascii', 8, 12) !== 'WEBP'
    || data.readUInt32LE(4) + 8 !== data.length) throw new Error('Invalid WebP signature');
  return data;
}

// Only published image URLs from the existing snapshot, never arbitrary client input.
// A failed download is nonfatal; the original CDN URL stays in both static and live data.
export async function prepareCmsMedia(dist, cms, fetcher = globalThis.fetch) {
  const candidates = new Map();
  for (const [collection, width] of Object.entries(widths)) {
    for (const record of cms[collection] || []) {
      const source = record.imgsrc?.url;
      if (optimizedUrl(source, width)) candidates.set(source, Math.max(width, candidates.get(source) || 0));
    }
  }
  const tasks = [...candidates.entries()].slice(0, 150);
  const mapping = {};
  const dir = join(dist, 'media', 'cms');
  await mkdir(dir, { recursive: true });
  let cursor = 0;
  await Promise.all(Array.from({ length: Math.min(4, tasks.length) }, async () => {
    while (cursor < tasks.length) {
      const [source, width] = tasks[cursor++];
      try {
        const response = await fetcher(optimizedUrl(source, width), {
          redirect: 'error', signal: AbortSignal.timeout(10000), headers: { Accept: 'image/webp' },
        });
        const data = await readWebp(response);
        const hash = createHash('sha256').update(data).digest('hex').slice(0, 32);
        await writeFile(join(dir, `${hash}.webp`), data);
        mapping[source] = `/media/cms/${hash}.webp`;
      } catch { /* Original URL remains usable. */ }
    }
  }));
  console.log(`CMS MEDIA: ${Object.keys(mapping).length}/${tasks.length} local (remaining images use CDN)`);
  return Object.fromEntries(Object.entries(mapping).sort(([a], [b]) => a.localeCompare(b)));
}
