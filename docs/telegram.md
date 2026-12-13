# Cassette.by: Telegram delivery

## Architecture

`CassetteForm.vue` is the only actual Vue form; `PageRight.vue` mounts it in `IndexPage.vue`. Both `/` (BE) and `/ru/` (RU) use the same `POST /sendmail.php`. The 12 localized static/SPA entry snapshots link to the appropriate home booking panel via `?contact=1`. No markup, frontend dependencies, email format, CMS, deployment inventory, or public routes are changed.

The PHP handler validates the existing fields, origin and rate limit once, builds the existing plain-text body once, and attempts mail and (if explicitly enabled) Telegram independently. The old `phone`/legacy `email` field contract, five requests per IP / ten minutes and sixty globally, headers, and JSON response stay compatible. An invalid channel config is treated as that channel's failure; missing shared config or invalid request/limiter prevents both channels.

| Email accepted | Telegram | HTTP response |
| --- | --- | --- |
| Yes | Disabled | 200 `accepted` |
| Yes | Accepted or failed | 200 `accepted` |
| No | Accepted | 200 `accepted` |
| No | Failed or disabled | 503 `mail_unavailable` |

Acceptance is not guaranteed inbox delivery. There is no queue or automatic retry; ambiguous timeouts can still cause duplicates if a visitor retries. The Telegram HTTP call has a 3-second connection and 8-second total timeout; the existing browser timeout is 15 seconds (local MTA latency also counts). One plain-text message uses the already bounded form body; Telegram documents a 4096-character limit. No `parse_mode`, link previews disabled, `protect_content` enabled, HTTPS certificate/hostname verified, redirects disabled. The application logs only a fixed channel failure marker, not submitted fields, addresses, tokens, API response bodies or exception messages. Hosting-level MTA/access logs are separate: confirm the host does not enable request-body logging, verbose cURL logging or unnecessary PHP `mail.log`/APM capture. Restrict group membership, bot access, backups and private-config permissions. `protect_content` is not a confidentiality guarantee; confirm privacy notice and authorization for transmitting customer information to Telegram before enabling.

## 1. Create a separate bot and private group

In [BotFather](https://t.me/BotFather), create a bot with `/newbot`. Use a unique username, e.g. `cassette_by_bot`, if available. Create a private, non-forum group `Cassette.by — Заявки`, add the bot and authorized staff only. The bot needs permission to send messages, not admin rights. Keep bot privacy mode enabled. Send `/start@YOUR_BOT_USERNAME` in the group. Do not send customer information during setup.

From the repository root, run:

```sh
python3 scripts/telegram-setup.py discover
```

Paste the bot token at the hidden prompt. Only the bot username and numeric group IDs are shown; no message contents or raw API responses. The expected ID is negative, typically `-100...` for a supergroup. If no group is listed, check bot membership and send the command addressed to the bot again. A new bot should not have a webhook; if Telegram returns HTTP 409, check the bot setup instead of disabling an unknown webhook.

```sh
python3 scripts/telegram-setup.py test
```

Enter the token at the hidden prompt and the group ID. The script checks the destination is a group/supergroup without a public username and asks before sending one synthetic message. It does not store secrets. Confirm the test message in the intended private group. If the group is migrated, use its new ID. Do not paste the token into chat, commands, URLs in browsers or screenshots. Rotate immediately via BotFather if exposed.

## 2. GitHub settings

In `glebovanton/cassette_site` repository Actions secrets and variables, add:

| Kind | Name | Value |
| --- | --- | --- |
| Secret | `TELEGRAM_BOT_TOKEN` | Cassette bot token |
| Secret | `TELEGRAM_CHAT_ID` | Negative ID of the intended group |
| Variable | `TELEGRAM_ENABLED` | `false` initially; `true` after setup |

Use the GitHub UI or run `gh secret set TELEGRAM_BOT_TOKEN` and `gh secret set TELEGRAM_CHAT_ID` interactively; never use plaintext values as shell arguments. `gh variable set TELEGRAM_ENABLED --body false` is safe. Keep all existing settings, including `FTP_AUTO_DEPLOY`, `FTP_ASSET_CLEANUP`, and `FTP_PROFILE` unchanged during migration. The flag is strictly `true` or `false` (unset/empty also means disabled). CI uses synthetic values in tests and scans the public build for configured real credentials, including common encodings. Real Telegram secrets are not passed to npm or the frontend. No Telegram requests are sent in CI.

## 3. s9 private configuration (ISPmanager)

**Important:** s9 FTPS root `/` is public. Do not upload a secret file to that account, use a public PHP setup endpoint, or change the FTPS permissions. The private file already read by the handler is `cassette-mail-config.php`, located at `dirname(__DIR__)` relative to the deployed `sendmail.php`, outside the public document root. Use the existing authorized private-file access in ISPmanager or coordinate with hosting support via a secure method. Verify mode `0600`/equivalent restricted access and PHP readability. Keep the existing `from`, `to`, `origins` values intact; add these entries to its returned PHP array (placeholders only):

```php
    'TELEGRAM_ENABLED' => false,
    'TELEGRAM_BOT_TOKEN' => 'BOT_TOKEN_FROM_BOTFATHER',
    'TELEGRAM_CHAT_ID' => '-1000000000000',
```

Use the real token and actual chat ID only in this private file. The flag is a PHP **boolean**, not a quoted string. Deploy code and test email with flag false; only then set it to `true`. If OPcache does not immediately reload the file, coordinate a PHP reload with the host. Do not overwrite the existing config from an example or create any public config backups. Keep private backups outside webroot.

The GitHub variable mirrors the desired state, and CI validates the secrets by generating a disposable private config with placeholder email values. That config is removed, never uploaded or used for sending. **Changing GitHub Secrets/Variables does not update s9 runtime configuration**. On s9 the server-side boolean is the actual kill switch. To disable immediately set it to `false` in the private file and set the repository variable to `false` to keep states aligned. Existing mail-only configurations without Telegram keys remain supported. For rotation update the GitHub secret and the private server config, then test. s9 requires PHP cURL and outbound verified HTTPS to `api.telegram.org`; confirm with a real test, not the mock tests.

### s2 rollback profile

The existing s2 deploy still generates `cassette-mail-config.php` with `0600`, uploads it to the private FTP parent and keeps it out of `public_html`. When enabled, the generator includes the validated Telegram credentials; false removes them. Invalid enabled credentials stop config generation before replacement. If rollback must be mail-only, set `TELEGRAM_ENABLED=false` before running s2 deployment. This does not disable s9 runtime by itself. The s9 private config policy and all existing FTPS safety checks are unchanged.

## 4. Local checks (no real deliveries)

```sh
php -l public/sendmail.php
php -l scripts/generate-mail-config.php
php -l tests/telegram-curl-stub.php
node tests/forms-smoke.mjs
python3 tests/mail-smoke.py
python3 tests/mail-config-smoke.py
python3 tests/ftps-deploy-smoke.py
```

PHP integration tests use a temporary loopback HTTP server, fake sendmail and injected cURL functions. They assert both channels, legacy/disabled configs, independently failed and thrown transports, HTTP/API errors, malformed replies, timeout, missing extension, invalid credentials, Unicode fields, request validation, per-IP/global rate limiting and absence of sensitive values in the application log. Frontend tests exercise the real component script with mocks in both locales, plus the 12 static booking links. The config tests cover atomic replacement, mode 0600, deduplication and credential scan. The existing CI also runs dependency audit, lint, CMS, analytics, player, routes, build, inventory, FTPS and scan checks. The local mocked tests do not establish that the real Telegram API or hosting network is reachable.

## 5. Safe release and live verification

- Apply only changed/new files on a feature branch; review `git diff`, run local tests and CI `check`. Preserve the existing `main` branch deployment controls.
- Merge only after tests pass. Use the existing workflow's manual `deploy` mode on `main` with `FTP_PROFILE=s9` (keep the pinned test IP and auto-deploy disabled during migration). If the migration has already finished, use the actual s9 settings. Do not switch DNS as part of this change.
- With the server flag false, submit one synthetic form and verify email works as before. Set the private flag true and mirror `TELEGRAM_ENABLED=true` in GitHub. Verify at most five requests per ten minutes from one IP: one in each locale, plus one via a service page's booking link, with unique synthetic labels. Confirm each actual receipt in the expected mailboxes and the private group. Test one more with flag false (email only), then re-enable and confirm both channels. Never use real customer data or intentionally disrupt the live MTA to test failure; use the local failure simulations.
- If Telegram does not arrive, check bot membership, group permissions, private flag, valid token/chat ID, server cURL/HTTPS connectivity and the fixed PHP log marker. Email must continue to work. Roll back quickly via the private flag, no frontend changes or redeploy needed; if code rollback is necessary, redeploy the previous verified commit using the existing workflow.

Reference: [Telegram Bot API — sendMessage](https://core.telegram.org/bots/api#sendmessage).
