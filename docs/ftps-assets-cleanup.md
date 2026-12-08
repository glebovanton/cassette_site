# FTPS asset retention and cleanup

Production deploys from `main` keep using the existing FTPS connection and atomic upload/checksum/rename mechanism. No new credentials, dependencies, cron, PHP endpoints, or changes to `.htaccess` are needed.

## Lifecycle

The only managed files are direct children of `dist/spa/assets/` with an eight-character Vite-style hash suffix and a recognized static asset extension (JS, CSS, fonts, images, audio/video). Names must match the strict allowlist in `scripts/deploy-ftps.py`. A matching filename alone never establishes ownership.

The manifest is `/cassette-asset-state.json` relative to the FTP account root (for this account, `/hosting2/cassetteby/cassette-asset-state.json`), mode `0600`, outside `public_html`. It stores paths, SHA-256 digests, the retirement timestamp, and the paths of published non-hashed text files that could reference assets. It contains no secrets. It uses the same verified atomic replacement as private configuration files.

1. Before uploading public files, persist the union of previously protected assets and the incoming build. Any asset returning to a build becomes active again. This protects both the old and partially published builds if a deployment fails.
2. Publish and verify the site exactly as before. The final home-page body checks (both domain variants) and the canonical `sendmail.php` GET=405 check now run inside the deploy script, before cleanup.
3. After successful verification, mark assets absent from the incoming build as retired, using the current UTC Unix timestamp. Never use file upload/modification time as retirement time.
4. On a successful deploy, delete a retired asset only after at least **7 full days** since retirement, only from `/public_html/assets/`, and only if the remote file is regular and its SHA-256 matches the recorded digest. A missing file is removed from the state; a changed file or symlink is left untouched. Failed or ambiguous cleanup does not mark a healthy deployment as failed. Remaining records can be retried on the next successful deploy.
5. If a previously deployed non-hashed text entry is missing from the new build but still exists on the server, cleanup and new retirements pause. This protects old routes left behind by the non-mirroring deploy. Review and remove or restore that entry separately. Once its absence is confirmed by FTP directory listings (including if its containing directory was removed), cleanup resumes.

The existing main-branch workflow concurrency group serializes deployments. Do not run a separate local/manual deploy or change the hosting files concurrently. `validate` and `preflight` are read-only with respect to the hosting and asset state.

## First deployment and existing files

If the state is absent, it starts empty and registers only the current build. **The first deployment does not delete historical files.** Old untracked files that existed on the server before adoption are not inferred from timestamps, filename patterns, or `.ftp-deploy-sync-state.json`. Keep the existing backup and handle those files separately if desired. All future assets registered by the mechanism will be eligible for automatic cleanup under the above rules.

The grace period runs from the first successful deployment in which an asset is no longer included, not from its original publication. Cleanup happens on a subsequent successful deploy after the period expires, not exactly at the seven-day mark. It does not create a scheduled job.

Nothing outside the managed hashed assets is removed: legal pages, `robots.txt`, `sitemap.xml`, PHP/configuration, `.htaccess`, stable assets in `js/` and `css/`, `media/cms/`, manually uploaded/untracked files, the old sync state, hosting files, and backup directories remain untouched.

## Enable, pause, and rollback

Automatic cleanup is enabled by default. To pause deletion, set the repository Actions variable `FTP_ASSET_CLEANUP=false` (Settings -> Secrets and variables -> Actions -> Variables). Deployments still update the state and retirement dates. Remove that variable or set it to `true` to resume. Other values are rejected before publishing.

Rollback by reverting application changes and deploying with this same mechanism; rollback assets are registered as active before the upload and their retirement dates reset. If you bypass the mechanism or restore an older deploy script, pause cleanup and review/reset the state before re-enabling it. If the private state is malformed, unreadable, or has unsafe permissions, publishing stops before public uploads; investigate the problem. After taking a backup, an operator may rename the state file to a private backup and redeploy to start tracking afresh (historical ownership is then intentionally lost, no unknown files are deleted).

A seven-day grace period reduces the risk to browser caches and open tabs but cannot guarantee indefinitely open tabs or externally hard-coded URLs. Builds are assumed to include all their hashed dependencies in the inventory. Avoid long-lived caching of HTML entrypoints; cache hashed assets separately. Do not manually reference obsolete hashed URLs. No cache-control or hosting configuration is changed by this patch.

The automation permanently removes matching expired files from the public directory; it does not accumulate a second copy on the server. Keep regular hosting backups and the source/build rollback path. An archived pre-adoption backup must remain outside `public_html`.

## Checks

```sh
python3 tests/ftps-deploy-smoke.py
python3 scripts/deploy-ftps.py validate
```

The offline FakeFTP suite tests first-run ownership, the exact grace boundary, failed publish, rollback, retained routes, checksums, symlinks, invalid/failed state writes, disabled cleanup, missing files, FTP deletion failures, validate/preflight isolation, and the ordering of cleanup after every production check. It performs no real network writes. Production logs show `ASSET STATE: OK`, `PUBLIC HTTP CHECK: OK`, `DEPLOY: OK`, and `ASSET CLEANUP: ...`; cleanup warnings explicitly identify incomplete/paused work. Live FTPS still needs validation by the first real workflow run.
