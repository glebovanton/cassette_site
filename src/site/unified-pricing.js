import { directions as legacyDirections, fallbackRate } from './calculator-pricing.js';

// Default rate for static rendering and unavailable live rates.
export const migrationRate = fallbackRate;
export const categoryFor = id => ({ choir: 'choir', ensemble: 'vocal_ensemble', band: 'uku_band' }[id] || 'individual');
export function pricingFor(records, code) {
  const matches = (records || []).filter(record => record.code === code);
  if (matches.length !== 1) return null;
  let value = matches[0].pricing;
  try { if (typeof value === 'string') value = JSON.parse(value); } catch { return null; }
  if (!value || !['USD', 'BYN'].includes(value.currency) || !Array.isArray(value.tariffs)) return null;
  if (!value.tariffs.length) return value.onRequest === true ? value : null;
  if (!value.tariffs.every(p => p && Number.isFinite(p.price) && p.price > 0 && ['trial','single','subscription','combined'].includes(p.type) && (p.type === 'combined' ? Number.isInteger(p.groupSessions) && p.groupSessions > 0 && Number.isInteger(p.individualSessions) && p.individualSessions > 0 : Number.isInteger(p.sessions) && p.sessions > 0) && (p.duration === undefined || [45,60].includes(p.duration)))) return null;
  return value;
}
export const amountByn = (p, currency, rate = migrationRate) => Math.round(p.price * (currency === 'USD' ? rate : 1));
const tariffMatches = (value, old) => value.tariffs.filter(p => p.type === (old.id === 'trial' ? 'trial' : old.count === 1 ? 'single' : 'subscription') && p.sessions === old.count && (p.duration === old.minutes || (old.id === 'trial' && p.duration === undefined)));
export function validatePricingRecords(records) {
  const required = ['individual', 'vocal_ensemble', 'choir', 'other', 'combined_vocal', 'founder', 'uku_band'];
  if (!Array.isArray(records) || records.some(record => !record || typeof record.code !== 'string' || !record.code.trim())) return false;
  const codes = records.map(record => record.code);
  if (new Set(codes).size !== codes.length || !required.every(code => codes.includes(code))) return false;
  if (!codes.every(code => pricingFor(records, code))) return false;
  return legacyDirections.every(d => {
    const value = pricingFor(records, categoryFor(d.id));
    return d.tariffs.every(old => tariffMatches(value, old).length === 1);
  });
}
export function directionsFor(records) {
  return legacyDirections.map(d => {
    const value = pricingFor(records, categoryFor(d.id));
    if (!value) return d;
    const tariffs = d.tariffs.map(old => {
      const matches = tariffMatches(value, old);
      return matches.length === 1 ? { ...old, usd: value.currency === 'USD' ? matches[0].price : matches[0].price / migrationRate, ...(value.currency === 'BYN' ? { byn: matches[0].price } : {}) } : null;
    });
    return tariffs.every(Boolean) ? { ...d, tariffs } : d;
  });
}
export function tariffText(p, currency, locale, rate = migrationRate) {
  const ru = locale === 'ru';
  const label = p.type === 'combined' ? `${p.groupSessions} ${ru ? 'групповых' : 'групавых'} + ${p.individualSessions} ${ru ? 'индивидуальных' : 'індывідуальных'}` : p.type === 'trial' ? (ru ? 'Пробное занятие' : 'Пробны занятак') : p.type === 'single' ? (ru ? 'Разовое занятие' : 'Разавы занятак') : `${p.sessions} ${ru ? 'занятий' : 'заняткаў'}`;
  return `${label}${p.duration ? ` · ${p.duration} ${ru ? 'мин' : 'хв'}` : ''} — ${amountByn(p, currency, rate)} BYN`;
}
