import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { evaluateAudit } from '../scripts/audit-dependencies.mjs';
const lock = JSON.parse(readFileSync('package-lock.json', 'utf8'));
const config = readFileSync('quasar.config.js', 'utf8');
const now = Date.parse('2026-12-30T12:00:00Z');
const minifier = 'html-minifier-terser';
const quasar = '@quasar/app-vite';
const path = Object.keys(lock.packages).find(p => p.endsWith('/' + minifier));
const counts = { info: 0, low: 0, moderate: 1, high: 1, critical: 0, total: 2 };
const report = { auditReportVersion: 2, metadata: { vulnerabilities: counts }, vulnerabilities: {
  [minifier]: { name: minifier, severity: 'high', nodes: [path], via: [{ name: minifier, dependency: minifier,
    url: 'https://github.com/advisories/GHSA-8hjf-fpv2-qp3w', severity: 'high' }] },
  [quasar]: { name: quasar, severity: 'moderate', nodes: [`node_modules/${quasar}`], via: [minifier] },
} };
const check = (r = report, l = lock, c = config, t = now, prod = false, status = 1) => evaluateAudit(r, status, l, c, t, prod);
assert.match(check(), /TEMPORARY EXCEPTION/);
assert.throws(() => check(report, lock, config, now, true), /Production/);
assert.throws(() => check(report, lock, config, Date.parse('2027-01-29')), /expired/);
assert.throws(() => check(report, lock, config.replace('minify: false', 'minify: true')), /mitigation/);
assert.throws(() => check(report, lock, config, now, false, 0), /Inconsistent/);
assert.throws(() => check({ error: 'network' }), /Invalid/);
let changed = structuredClone(report);
changed.vulnerabilities[minifier].via[0].url += '-new';
assert.throws(() => check(changed), /Unknown/);
changed = structuredClone(report);
changed.vulnerabilities[quasar].via.push('other');
assert.throws(() => check(changed), /Unexpected Quasar/);
changed = structuredClone(report);
changed.vulnerabilities[minifier].via[0].severity = 'critical';
assert.throws(() => check(changed), /Unknown/);
const changedLock = structuredClone(lock);
changedLock.packages[path].version = '8.0.0';
assert.throws(() => check(report, changedLock), /version/);
changedLock.packages[path].version = '7.2.0';
changedLock.packages[path].dev = false;
assert.throws(() => check(report, changedLock), /version/);
changed = structuredClone(report);
changed.vulnerabilities.other = { name: 'other', severity: 'low' };
changed.metadata.vulnerabilities.low = 1;
changed.metadata.vulnerabilities.total = 3;
assert.throws(() => check(changed), /Unexpected vulnerable package/);
const clean = { auditReportVersion: 2, vulnerabilities: {}, metadata: { vulnerabilities: { info: 0, low: 0, moderate: 0, high: 0, critical: 0, total: 0 } } };
assert.match(check(clean, lock, config, Date.parse('2027-02-01'), true, 0), /PASS/);
console.log('SECURITY GATE: OK (known advisories, expiry, production, unknown risks, versions, mitigation, audit errors)');
