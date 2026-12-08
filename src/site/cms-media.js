const imageCollections = ['allTeachers', 'allStudents', 'allFeedbacks'];

export function localizeCmsImages(data, mapping = {}) {
  const localized = { ...data };
  for (const collection of imageCollections) {
    if (!Array.isArray(data?.[collection])) continue;
    localized[collection] = data[collection].map((record) => {
      const source = record.imgsrc?.url;
      const local = Object.prototype.hasOwnProperty.call(mapping, source) ? mapping[source] : null;
      if (typeof local !== 'string' || !/^\/media\/cms\/[a-f0-9]{32}\.webp$/.test(local)) return record;
      return { ...record, imgsrc: { ...record.imgsrc, url: local, originalUrl: source } };
    });
  }
  return localized;
}

export function readCmsMediaMap(doc = globalThis.document) {
  try { return JSON.parse(doc?.getElementById('cassette-media-map')?.textContent || '{}') || {}; } catch { return {}; }
}
