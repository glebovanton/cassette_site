# Cassette deployment profile: s9 / ISPmanager

This profile publishes only the public static build and public PHP handlers. The hosting provider manages the private PHP configuration outside the document root.

## GitHub Actions settings

Set repository **Variables**:

| Variable | Value |
|---|---|
| `FTP_PROFILE` | `s9` |
| `FTP_HOST_S9` | `s9.domain.by` |
| `FTP_DIR_S9` | `/` |
| `FTP_TEST_IP` | `93.84.119.244` (confirm with hosting if the server IP changes) |
| `FTP_ASSET_CLEANUP` | `true` |

Set repository **Secrets**:

- `FTP_USERNAME_S9` — the new s9 deployment account.
- `FTP_PASSWORD_S9` — the new s9 deployment password.
- Keep `DATOCMS_API_TOKEN` (or the existing legacy token secret) for the build-time CMS fetch and secret scan.

Keep the existing `FTP_HOST`, `FTP_DIR`, `FTP_USERNAME` and `FTP_PASSWORD` values for s2 unchanged until migration and rollback are formally complete. The workflow selects the `_S9` values only when `FTP_PROFILE=s9`. The `s9` workflow does not upload mail/CMS private configuration and does not need `MAIL_TO`/`MAIL_FROM` to deploy; those values are already held in the host-managed private mail configuration. The s2 rollback profile still uses the existing mail variables and secrets.

## What the workflow does on s9

- Verifies that `cassette.by` resolves to `FTP_TEST_IP` before making HTTP checks. On GitHub-hosted runners it adds a temporary `/etc/hosts` mapping for `cassette.by` and `www.cassette.by`, so the checks reach s9 before public DNS changes.
- Connects by explicit FTPS to `s9.domain.by:21` and requires the FTP root `/` to contain the current public site.
- Does not upload `cassette-mail-config.php` or `cassette-cms-config.json`. Those files, the CMS cache/lock and the mail rate-limit state must remain outside the public document root and under hosting-provider control.
- Generates `cms-query.json` from the source GraphQL query. This query is public site metadata and contains no DatoCMS token; the private token remains outside the document root.
- Keeps the asset manifest at `/cassette-asset-state.json` with mode `0600`. Because the s9 FTP root is public, preflight and each state write verify that it cannot be read over HTTPS.
- Uses a unique hidden staging file, verifies its mode and SHA-256, verifies it is not publicly readable, then atomically renames it into the target path. Preflight checks rename/overwrite into `assets/` and `.well-known/`.

If s9 preflight cannot prove that dotfile staging and a non-dotfile mode-0600 state file are inaccessible over HTTP, **do not deploy**. The first real asset-state write is checked again before any public build files are uploaded. If a check fails, stop and ask hosting support to deny access to the state file or provide a private state directory accessible to the deployment account without exposing the private PHP configuration.

## Safe rollout

1. Set the s9 Variables and new FTP Secrets only when ready to test. Do not change public DNS.
2. Run GitHub Actions manually on `main` with mode `preflight`. It performs disposable staging/rename probes and removes them; it does not publish the build or modify the asset manifest.
3. If preflight succeeds, run mode `deploy`. The workflow routes all HTTP checks to `93.84.119.244` using the temporary runner hosts mapping and verifies the uploaded build before finishing asset cleanup.
4. Recheck the s9 copy in a browser using the local `/etc/hosts` override. Verify the form and receipt of a real test email.
5. Coordinate the mailbox synchronization, DNS switch and maintenance window with Domain.by. Switch public DNS only after explicit approval and a successful s9 test.
6. After DNS propagation, remove the local `/etc/hosts` override and verify the public site from a normal network.

## Private configuration and future updates

The s9 deployment account cannot update the private mail/CMS config files. The provider-installed files must remain readable by PHP and outside the public document root. The public GraphQL query is updated by CI via `cms-query.json`; the DatoCMS token remains private. If the token, sender, recipient list or allowed origins change, coordinate a private-config update with hosting support (or arrange a separate, narrowly scoped private-config deployment mechanism). Do not copy private files into the public FTP root.

For the Telegram notification flag, secrets, and safe rollout, see [Telegram delivery](telegram.md). GitHub variables do not update the s9 private runtime config; disable Telegram in the private PHP config directly.

## Rollback

The `s2` profile remains in the deploy script for rollback. To return to s2, set `FTP_PROFILE=s2`; the workflow automatically resumes using the original `FTP_HOST`, `FTP_DIR`, `FTP_USERNAME` and `FTP_PASSWORD` values. Run `preflight` before any deploy. Do not remove the old s2 account, files or backups until the new server and DNS cutover are accepted.
