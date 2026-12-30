import { fallbackRate, validRate } from './calculator-pricing.js';
const key = 'cassette-usd-rate-v1';
const retryMs = 300000;
const formatter = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Minsk', year: 'numeric', month: '2-digit', day: '2-digit' });
const day = time => {
  const parts = Object.fromEntries(formatter.formatToParts(time).map(({ type, value }) => [type, value]));
  return `${parts.year}-${parts.month}-${parts.day}`;
};
let pending;
let memory;
let retryAt = 0;
export function readRate() {
  if (memory) return memory;
  try {
    const value = JSON.parse(localStorage.getItem(key));
    if (validRate(value?.rate) && Number.isFinite(value.time) && value.time <= Date.now()) return (memory = value);
  } catch { /* Optional storage. */ }
  return { rate: fallbackRate, time: 0 };
}
export function refreshRate() {
  const cached = readRate();
  const now = Date.now();
  if (cached.date === day(now) || now < retryAt) return Promise.resolve(cached.rate);
  if (!pending) pending = (async () => {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 4000);
    try {
      const response = await fetch('https://api.nbrb.by/exrates/rates/431', { signal: controller.signal, credentials: 'omit', referrerPolicy: 'no-referrer' });
      if (!response.ok) return cached.rate;
      const data = await response.json();
      const date = typeof data.Date === 'string' ? data.Date.slice(0, 10) : '';
      if (data.Cur_Abbreviation !== 'USD' || data.Cur_Scale !== 1 || !validRate(data.Cur_OfficialRate) || !/^\d{4}-\d{2}-\d{2}$/.test(date) || date > day(Date.now()) || (cached.date && date < cached.date)) return cached.rate;
      memory = { rate: data.Cur_OfficialRate, time: Date.now(), date };
      try { localStorage.setItem(key, JSON.stringify(memory)); } catch { /* Optional storage. */ }
      return memory.rate;
    } catch { return cached.rate; } finally {
      clearTimeout(timeout);
      retryAt = memory?.date === day(Date.now()) ? 0 : Date.now() + retryMs;
    }
  })().finally(() => { pending = undefined; });
  return pending;
}
