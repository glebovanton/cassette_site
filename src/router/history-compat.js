import { spaIds, pagePath } from '../site/pages.js';

// Legacy hash links keep their original, Belarusian-default destinations.
export const pagePaths = Object.freeze(Object.fromEntries(spaIds.filter((id) => id !== 'home').map((id) => [id, pagePath(id)])));

// Only migrate known legacy Vue Router hashes at the root. Preserve query
// parameters and anchors, never navigate to an arbitrary or external URL.
export function legacyHistoryTarget({ pathname, search, hash }) {
  if (pathname !== '/' && pathname !== '/index.html') return null;
  const match = /^#\/(?:(students|feedback|temp)\/?)?([?#].*)?$/.exec(hash);
  if (!match) return null;
  // The retired countdown has no standalone page anymore.
  const route = match[1] && match[1] !== 'temp' ? pagePaths[match[1]] : '/';
  const suffix = match[2] || '';
  const hashIndex = suffix.indexOf('#');
  const anchor = hashIndex === -1 ? '' : suffix.slice(hashIndex);
  const query = hashIndex === -1 ? suffix : suffix.slice(0, hashIndex);
  const combined = [search.slice(1), query.slice(1)].filter(Boolean).join('&');
  return `${route}${combined ? `?${combined}` : ''}${anchor}`;
}
