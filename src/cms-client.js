const collections = ['allServices', 'allStudents', 'allTeachers', 'allFeedbacks', 'allPrices'];

export function createCmsClient(snapshot, fetcher = (...args) => globalThis.fetch(...args), timeoutMs = 8000) {
  let pending;

  async function fetchCms() {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const response = await fetcher('/cms.php', {
        signal: controller.signal,
        credentials: 'omit',
        headers: { Accept: 'application/json' },
      });
      if (!response.ok) throw new Error('CMS unavailable');
      const data = await response.json();
      if (!data || !collections.every((key) => Array.isArray(data[key])
        && data[key].every((record) => record && typeof record === 'object' && !Array.isArray(record)))) {
        throw new Error('Invalid CMS response');
      }
      return data;
    } catch {
      return snapshot;
    } finally {
      clearTimeout(timeout);
    }
  }

  // One request per SPA load; both languages and all sections share it.
  return () => {
    pending ||= fetchCms();
    return pending;
  };
}
