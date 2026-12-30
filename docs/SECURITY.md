# Temporary build dependency exception

Decision proposed 2026-12-30; requires maintainer acceptance before merge.
Expires 2027-01-29 00:00 UTC. Do not extend automatically.

Production npm audit must report zero vulnerabilities. The full audit may only
accept the eight exact GitHub advisories and severities listed in
`scripts/audit-dependencies.mjs`, for dev-only html-minifier-terser 7.2.0 and
its Quasar App Vite 3.10.4 parent. Unknown packages/advisories, changed severity,
version or dependency scope, malformed reports and audit failures block CI.
The full report remains visible in CI logs.

Mitigation: Quasar build.minify is false; Vite JS/CSS minification is enabled
separately. The Quasar HTML minifier call is bypassed for the SPA build. The
package is still installed and imported; this is not a vulnerability fix.
The config text check is a regression guard, not a proof of non-execution.
Keep build inputs trusted and review changes to the build configuration.

Before expiry, check upstream releases and npm audit. Remove the exception
and restore normal audit enforcement once a compatible fixed release is
available. Re-test build, SEO, pricing and public output. If no fix is available,
review the risk explicitly; expiry blocks affected builds by design.

Local verification: `node tests/audit-dependencies.mjs` and
`node scripts/audit-dependencies.mjs`. CI runs both before building.
