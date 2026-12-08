# Cassette.by — GA4

Measurement ID: `G-ZDVFKE14K3`. Stream ID: `16504386267`. The GA4 ID is public, not a credential. No GTM container, npm dependency or PHP change is needed.

## Architecture

- `public/js/cassette-analytics.js`: shared deferred runtime for Vue SPA and all generated standalone service pages. Only `https://cassette.by` sends GA4 data; development URLs show the UI but do not load Google.
- `public/css/cassette-banner.css`: shared style for the existing contract banner and GA4 banner. Vue teleports its existing contract banner into the shared stack; the two banners remain independent and do not overlap. Both languages support Yes (left), No (right), and reopening the decision via cookie settings.
- Route readiness is signaled after the Vue router updates metadata; static pages read their generated canonical tag directly. One manual `page_view` per canonical navigation; panel query/hash changes do not count as separate pages. Back-forward cache restoration is handled. Unknown pages without a canonical tag do not send a page view.
- Decisions are kept for 180 days in `cassette.analytics.v1`. Refusal disables GA4, clears visible `_ga` cookies at the site root and keeps the UI usable. The choice syncs between open tabs. If storage is blocked, the choice is held in memory.

## Consent policy

The delivered default is **opt-in** (`DEFAULT_MODE = 'opt-in'` in the GA4 runtime). The tag does not load before affirmative consent. The requested Exclusivebar-style opt-out mode is implemented and tested, but not enabled by default for this Belarusian site. Set `DEFAULT_MODE = 'opt-out'` only after the operator has confirmed a lawful basis for default-on analytics in every applicable jurisdiction. An ignored prompt is not affirmative consent. The two mode-specific texts accurately describe the behavior. Consent Mode v2 always denies advertising storage, advertising user data and personalization. No cookieless pings are intentionally sent before consent in opt-in mode.

Before production, the site operator must verify the published privacy policy, disclosures about Google, cookies, data retention and cross-border transfer, and any required separate consent. The supplied source archive did not include legal documents, so they are not modified. The existing Meta Pixel and Crisp integration are not changed by this patch; the GA4 popup controls **only GA4**, not those other services. Their separate consent requirements must be reviewed independently.

Official references:
- https://t.me/s/cpd_by/440 (Belarus personal-data regulator on nonessential cookies and consent)
- https://developers.google.com/tag-platform/security/concepts/consent-mode

## GA4 settings before deployment

In Admin > Data streams > Cassette Website, switch **Enhanced measurement OFF**. This implementation supplies its own page views, outbound social/messenger/telephone click events and successful form event. Disabling automatic enhanced measurement prevents competing history, outbound, form and search events, which may contain URLs or input values. No tag manager setup is required. Review Google Signals / ads personalization in the property settings; leave them disabled. No data should be sent to a different GA4 property.

Events:

| Event | Trigger |
| --- | --- |
| `page_view` | canonical page, including SPA navigation and static entry |
| `generate_lead` | mail handler returns `ok: true` |
| `click_phone` | `tel:` or `callto:` link |
| `click_messenger` | known messenger link; only `platform` |
| `click_social` | known social link; only `platform` |

Form values, raw outbound URLs, query strings, hashes and arbitrary external referrer paths are not explicitly sent by this integration. Page locations use canonical paths and external referrers use origins. As a result, custom UTM query details are not explicitly retained in our manual events. Google Analytics may still collect standard device/network information under its own behavior after consent. Review property data redaction and privacy settings before deployment.

## Verification

```sh
node tests/analytics-smoke.mjs
node tests/history-routes-smoke.mjs
npm run lint
npm run build
python3 scripts/deploy-ftps.py validate
```

The analytics test is part of GitHub Actions. After build, serve the SPA on localhost to inspect the two banners, language switching, consent storage and mobile layout. GA4 network traffic is intentionally disabled on localhost. Production verification: use an unblocked browser, clear the site decision and GA cookies, inspect network before and after consent, use GA4 Realtime/DebugView, visit a static service and a Vue page, verify one `page_view` per navigation and the five custom events. Ensure that rejected consent stays rejected on reload and that `/sendmail.php` continues to work; avoid real test submissions unless coordinated with the mail recipients. Mark `generate_lead` as a key event in GA4.
