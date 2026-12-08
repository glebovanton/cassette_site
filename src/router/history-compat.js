// Static SPA entry points. Keep this list in sync with deploy-ftps.py.
export const pagePaths = Object.freeze({ students: '/students/', feedback: '/feedback/', temp: '/temp/' });

// Only migrate known legacy Vue Router hashes at the root. Preserve query
// parameters and anchors, never navigate to an arbitrary or external URL.
export function legacyHistoryTarget({ pathname, search, hash }) {
  if (pathname !== '/' && pathname !== '/index.html') return null;
  const match = /^#\/(?:(students|feedback|temp)\/?)?([?#].*)?$/.exec(hash);
  if (!match) return null;
  const route = match[1] ? pagePaths[match[1]] : '/';
  const suffix = match[2] || '';
  const hashIndex = suffix.indexOf('#');
  const anchor = hashIndex === -1 ? '' : suffix.slice(hashIndex);
  const query = hashIndex === -1 ? suffix : suffix.slice(0, hashIndex);
  const combined = [search.slice(1), query.slice(1)].filter(Boolean).join('&');
  return `${route}${combined ? `?${combined}` : ''}${anchor}`;
}
