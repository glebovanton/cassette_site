# Agentic discovery, accessibility and lightweight performance fixes

## Discovery

`create-route-entries.mjs` generates `/llms.txt` and `/.well-known/ard.json` from the existing public site manifest. The ARD v0.91 proposal uses one read-only information resource with the IANA media type `text/plain`; no MCP server, booking action, personal data or fictitious API is advertised. The generated head contains `rel="ard"`. The 11 canonical URLs are unchanged. No duplicate legacy AI catalog is added.

References:
- https://developer.chrome.com/docs/lighthouse/agentic-browsing/llms-txt
- https://github.com/ards-project/ard-spec/blob/main/spec/ard.md
- https://github.com/ards-project/ard-spec/blob/main/spec/schemas/ard-entry.schema.json

FTPS allows exactly the generated `.well-known/ard.json` inside `.well-known` and checks HTTP 200, correct MIME type and exact response bytes on both hostnames (including the existing canonical redirect). Other hidden files remain forbidden. Existing ACME and hosting files are not changed. The private asset state schema and 7-day grace period are unchanged. CI already executes the extended route and FTPS tests.

## Frontend

- One `main` landmark for the SPA; native heading ranks on home sections, feedback and students. Heading CSS keeps the former typography.
- Native lazy loading and `object-fit: cover` for the two gallery pages instead of the VueLazyload boot plugin. Existing image placeholders and CSS sizes are retained. Browsers without native lazy loading simply load images eagerly. Do not remove the PNG fallback.
- Partner images have dimensions and meaningful alt text where identifiable. The third logo has a pixel-identical, lossless WebP (53,588 bytes vs 135,508 bytes), with original PNG fallback via `picture`. Other artwork is unchanged.
- `npm uninstall vue-lazyload --ignore-scripts` updates the actual local dependency and lockfile, which were not in the supplied src-only archive. No new dependency.

## Verification

```sh
npm uninstall vue-lazyload --ignore-scripts
node tests/history-routes-smoke.mjs
node tests/analytics-smoke.mjs
node tests/player-smoke.mjs
python3 tests/ftps-deploy-smoke.py
npm run lint
npm run build
python3 scripts/deploy-ftps.py validate
```

Expected: 12 generated pages, 11 sitemap URLs, two new discovery files, 27 FTPS tests. No `lazyload-*.js` bundle. Check both locales and home/contacts/price panel, student gallery and feedback/video page on mobile and desktop. Confirm the two new files by GET after deployment and repeat Lighthouse. A new performance/accessibility score cannot be guaranteed before the real build and audit.

## Hosting-only follow-up (not included in patch)

The PageSpeed report also lists modern HTTP, cache lifetime, render-blocking requests and fonts. Do not rewrite live `.htaccess` or turn on broad cache rules blindly. First inspect response headers and the expanded Lighthouse resource tables. HTML, robots, manifests, CMS and non-hashed resources must not receive immutable year-long caching. Hashed assets can use a long cache lifetime after verifying existing cPanel/Apache capabilities. HTTP/2 or HTTP/3 support is a hosting/proxy concern. Third-party scripts and fonts need separate measurement. No changes to the GA4 consent choice, Facebook Pixel or Crisp are made here.
