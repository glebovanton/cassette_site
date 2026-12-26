import { fallbackRate, validRate } from './calculator-pricing.js';
const key = 'cassette-usd-rate-v1';
let pending;
export function readRate() {
  try {
    const value = JSON.parse(localStorage.getItem(key));
    if (validRate(value?.rate) && Number.isFinite(value.time) && value.time <= Date.now()) return value;
  } catch { /* Optional storage. */ }
  return { rate: fallbackRate, time: 0 };
}
export function refreshRate() {
  const cached = readRate();
  if (Date.now() - cached.time < 86400000) return Promise.resolve(cached.rate);
  if (!pending) pending = (async () => {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 4000);
    try {
      const response = await fetch('https://api.nbrb.by/exrates/rates/431', { signal: controller.signal, credentials: 'omit', referrerPolicy: 'no-referrer' });
      if (!response.ok) return cached.rate;
      const data = await response.json();
      if (data.Cur_Abbreviation !== 'USD' || data.Cur_Scale !== 1 || !validRate(data.Cur_OfficialRate)) return cached.rate;
      try { localStorage.setItem(key, JSON.stringify({ rate: data.Cur_OfficialRate, time: Date.now() })); } catch { /* Optional storage. */ }
      return data.Cur_OfficialRate;
    } catch { return cached.rate; } finally { clearTimeout(timeout); }
  })().finally(() => { pending = undefined; });
  return pending;
}
