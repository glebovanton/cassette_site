# FTPS asset retention and cleanup

Production deploys keep using explicit FTPS and the manifest-owned cleanup mechanism. The same seven-day grace period and SHA-256 ownership checks apply to both supported hosting profiles.

## State location by profile

- **s2 / cPanel:** `/cassette-asset-state.json` relative to the FTP account root (for this account, `/hosting2/cassetteby/cassette-asset-state.json`), mode `0600`, outside `public_html`.
- **s9 / ISPmanager:** `/cassette-asset-state.json` relative to the FTP account root, which is also the public document root. This manifest contains only public asset paths, SHA-256 digests, timestamps and published entry paths; it contains no credentials or private CMS/mail configuration. It is created with mode `0600`, and every write is refused unless an HTTP check confirms that the file returns 403 or 404. Preflight creates and removes a disposable 0600 state-visibility probe and confirms that it returns 403 or 404; each real state write is checked again. If the probe or state file is readable, deployment stops; ask hosting support for a private state directory or a server-side deny rule before proceeding.

On s9, the deploy account cannot access the host-managed private PHP configuration. CI therefore never uploads `cassette-mail-config.php`, `cassette-cms-config.json`, the CMS cache/lock or the mail rate-limit file. Those remain outside the document root under hosting-provider control.

## Upload staging and atomic replacement

Every upload is first written to a unique dotfile with mode `0600`, then checksum-verified, assigned its final mode, and renamed into place. On s2, the temporary file is staged in the private FTP root. On s9, the FTP root is public: the temporary file is staged in that root under a dotfile name. Before any public deployment, preflight verifies that such a file remains inaccessible over HTTPS (403/404) even after it is assigned mode `0644`, and verifies cross-directory atomic rename/overwrite into both `assets/` and `.well-known/`. If the hosting configuration allows the temporary dotfile to be read, preflight/deploy stops before publishing anything. Do not weaken this check or upload through a public temporary filename.

## Lifecycle

The only managed files are direct children of `dist/spa/assets/` with an eight-character Vite-style hash suffix and a recognized static asset extension (JS, CSS, fonts, images, audio/video). Names must match the strict allowlist in `scripts/deploy-ftps.py`. A matching filename alone never establishes ownership.

The manifest stores paths, SHA-256 digests, retirement timestamps, and paths of published non-hashed text files that could reference assets. It is persisted before any public files are uploaded, including when a deploy later fails.

1. Before uploading public files, persist the union of previously protected assets and the incoming build. Any asset returning to a build becomes active again. This protects both the old and partially published builds if a deployment fails.
2. Publish and verify the site. Checks cover the public CMS query and endpoint, every static route, every SEO/discovery file, the home page and the mail endpoint's expected GET=405 response.
3. After successful verification, mark assets absent from the incoming build as retired, using the current UTC Unix timestamp. Never use file upload/modification time as retirement time.
4. On a successful deploy, delete a retired asset only after at least **7 full days** since retirement, only from the public `assets/` directory, and only if the remote file is regular and its SHA-256 matches the recorded digest. A missing file is removed from the state; a changed file or symlink is left untouched. Failed or ambiguous cleanup does not mark a healthy deployment as failed. Remaining records can be retried on the next successful deploy.
5. If a previously deployed non-hashed text entry is missing from the new build but still exists on the server, cleanup and new retirements pause. This protects old routes left behind by the non-mirroring deploy. Review and remove or restore that entry separately. Once its absence is confirmed by FTP directory listings (including if its containing directory was removed), cleanup resumes.

The existing main-branch workflow concurrency group serializes deployments. Do not run a separate local/manual deploy or change hosting files concurrently. `validate` is build-only. `preflight` checks the FTP layout and performs disposable rename/visibility probes; it does not change existing site files or asset state.

## First deployment and existing files

If the state is absent, it starts empty and registers only the current build. **The first deployment does not delete historical files.** Old untracked files that existed on the server before adoption are not inferred from timestamps, filename patterns, or `.ftp-deploy-sync-state.json`. Keep the existing backup and handle those files separately if desired. All future assets registered by the mechanism will be eligible for automatic cleanup under the above rules.

The grace period runs from the first successful deployment in which an asset is no longer included, not from its original publication. Cleanup happens on a subsequent successful deploy after the period expires, not exactly at the seven-day mark. It does not create a scheduled job.

Nothing outside the managed hashed assets is removed: legal pages, `robots.txt`, `sitemap.xml`, PHP/configuration, `.htaccess`, stable assets in `js/` and `css/`, `media/cms/`, manually uploaded/untracked files, old sync state, hosting files and backup directories remain untouched.

## Enable, pause, and rollback

Automatic cleanup is enabled by default. To pause deletion, set the repository Actions variable `FTP_ASSET_CLEANUP=false` (Settings -> Secrets and variables -> Actions -> Variables). Deployments still update the state and retirement dates. Remove that variable or set it to `true` to resume. Other values are rejected before publishing.

Rollback by reverting application changes and deploying with the same profile. Rollback assets are registered as active before the upload and their retirement dates reset. If you bypass the mechanism or restore an older deploy script, pause cleanup and review/reset the state before re-enabling it. If the state is malformed, unreadable, or has unsafe permissions, publishing stops before public uploads; investigate the problem. After taking a backup, an operator may rename the state file to a backup and redeploy to start tracking afresh (historical ownership is then intentionally lost, no unknown files are deleted).

A seven-day grace period reduces the risk to browser caches and open tabs but cannot guarantee indefinitely open tabs or externally hard-coded URLs. Builds are assumed to include all their hashed dependencies in the inventory. Avoid long-lived caching of HTML entrypoints; cache hashed assets separately. No cache-control or hosting configuration is changed by this patch.

The automation permanently removes matching expired files from the public `assets/` directory; it does not accumulate a second copy on the server. Keep regular hosting backups and the source/build rollback path. An archived pre-adoption backup must remain outside the public document root.

## Checks

```sh
python3 tests/ftps-deploy-smoke.py
python3 scripts/deploy-ftps.py validate
```

The offline FakeFTP suite tests first-run ownership, the exact grace boundary, failed publish, rollback, retained routes, checksums, symlinks, invalid/failed state writes, disabled cleanup, missing files, FTP deletion failures, s2/s9 layouts, s9 private staging visibility, and cleanup ordering. It performs no real network writes. Live FTPS still needs validation by the first real workflow preflight.
