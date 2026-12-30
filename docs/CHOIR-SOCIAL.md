# Choir social conversion

The dedicated choir TikTok profile is linked from the choir service and beginner choir article in both locales. The shared profile configuration is in `src/site/socials.js`. The WebPage schema uses `relatedLink`, not the studio's `sameAs` (the account is choir-specific). No embeds, external scripts or images are added.

GA4 uses the existing consent-aware `click_social` event with `platform: tiktok` and canonical `page_location`. No outbound URL or arbitrary query is sent. The existing `generate_lead` event is unchanged. In GA4, inspect `click_social` by platform and page location; register platform as an event-scoped custom dimension if not already registered. For inbound traffic inspect Traffic acquisition by session source/medium and landing page, then `generate_lead` key events. A clean profile link is https://cassette.by/ru/choir/. Referrer attribution may be lost in TikTok's in-app browser; direct traffic cannot reliably be attributed to TikTok. Do not interpret clicks to TikTok as incoming leads.

After deployment verify all four localized pages, consent behavior and GA4 DebugView/Realtime with a consented browser. Check the profile link with the account owner. Individual video previews are deferred until exact video URLs and approved assets are supplied.
