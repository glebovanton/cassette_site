import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

const minifier = 'html-minifier-terser';
const quasar = '@quasar/app-vite';
const expires = Date.parse('2027-01-29T00:00:00Z');
const allowed = new Map([
  ['GHSA-rhj3-8v7v-9x9v', 'moderate'], ['GHSA-8hjf-fpv2-qp3w', 'high'],
  ['GHSA-64vc-xmc6-68xc', 'moderate'], ['GHSA-w94h-pxwq-2r67', 'moderate'],
  ['GHSA-8qm5-hj8f-2jcg', 'moderate'], ['GHSA-fqqw-8w82-9whr', 'high'],
  ['GHSA-xj2w-hgmw-33h3', 'moderate'], ['GHSA-xwg2-h89f-j6f4', 'moderate'],
]);

function requireCondition(condition, message) {
  if (!condition) throw new Error(message);
}

export function evaluateAudit(report, status, lock, config, now = Date.now(), production = false) {
  requireCondition(report?.auditReportVersion === 2 && !report.error && report.vulnerabilities &&
    typeof report.vulnerabilities === 'object' && !Array.isArray(report.vulnerabilities), 'Invalid npm audit report');
  const entries = Object.entries(report.vulnerabilities);
  const counts = report.metadata?.vulnerabilities;
  requireCondition(counts && counts.total === entries.length && [0, 1].includes(status) &&
    status === (entries.length ? 1 : 0), 'Inconsistent audit result');
  for (const severity of ['info', 'low', 'moderate', 'high', 'critical']) {
    requireCondition(counts[severity] === entries.filter(([, v]) => v.severity === severity).length,
      'Inconsistent severity counts');
  }
  if (!entries.length) return 'PASS: no vulnerabilities';
  requireCondition(!production, 'Production vulnerabilities are not allowed');
  requireCondition(now < expires, 'Temporary HTML minifier exception expired');
  requireCondition(/\bbuild:\s*\{\s*\/\/ Disable Quasar HTML minification until upstream security fixes\.\s*minify:\s*false\s*,/.test(config),
    'Expected HTML minification mitigation missing');
  const packages = lock?.packages || {};
  for (const [name, vulnerability] of entries) {
    requireCondition([minifier, quasar].includes(name) && vulnerability.name === name, `Unexpected vulnerable package: ${name}`);
    requireCondition(Array.isArray(vulnerability.nodes) && vulnerability.nodes.length > 0 &&
      Array.isArray(vulnerability.via) && vulnerability.via.length > 0, `Invalid audit entry: ${name}`);
    const version = name === minifier ? '7.2.0' : '3.10.4';
    requireCondition(vulnerability.nodes.every(path => (path === `node_modules/${name}` ||
      (name === minifier && path === `node_modules/${quasar}/node_modules/${name}`)) &&
      packages[path]?.dev === true && packages[path]?.version === version), `Unexpected dependency path/version: ${name}`);
    if (name === quasar) {
      requireCondition(vulnerability.severity === 'moderate' && vulnerability.via.length === 1 &&
        vulnerability.via[0] === minifier && Object.hasOwn(report.vulnerabilities, minifier), 'Unexpected Quasar advisory');
    } else {
      requireCondition(vulnerability.severity === 'high' || vulnerability.severity === 'moderate', 'Unexpected minifier severity');
      requireCondition(vulnerability.via.every(v => v && typeof v === 'object' && v.name === minifier &&
        v.dependency === minifier && typeof v.url === 'string' &&
        allowed.has(v.url.replace('https://github.com/advisories/', '')) &&
        allowed.get(v.url.replace('https://github.com/advisories/', '')) === v.severity &&
        v.url.startsWith('https://github.com/advisories/GHSA-')), 'Unknown or changed HTML minifier advisory');
    }
  }
  return 'TEMPORARY EXCEPTION: known build-only HTML minifier advisories; expires 2027-01-29 UTC';
}

function runAudit(production, lock, config) {
  const result = spawnSync('npm', ['audit', '--json', ...(production ? ['--omit=dev'] : [])], {
    encoding: 'utf8', timeout: 120000, maxBuffer: 8 * 1024 * 1024,
  });
  if (result.error) throw result.error;
  if (result.stderr) console.error(result.stderr);
  const report = JSON.parse(result.stdout);
  console.log(JSON.stringify(report, null, 2));
  console.log(evaluateAudit(report, result.status, lock, config, Date.now(), production));
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  try {
    const lock = JSON.parse(readFileSync('package-lock.json', 'utf8'));
    const config = readFileSync('quasar.config.js', 'utf8');
    runAudit(true, lock, config);
    runAudit(false, lock, config);
  } catch (error) {
    console.error('SECURITY GATE FAILED:', error.message);
    process.exitCode = 1;
  }
}
