# Set up the K2 Unlocked release pipeline

This guide is for maintainers who configure GitHub repositories, credentials,
release permissions, package signing, and Pages. Complete this setup once
before the first coordinated release.

For everyday release operations, see [Release K2 Unlocked](../release.md).
You do not need to repeat this setup for each release.

## 1. Configure the repositories and branches

The participating projects are the K2 Unlocked distribution, Package Feed,
Platform, Platform Services, Camera, Config, Creality Bridge, Fluidd, Klipper,
Mainsail, Moonraker, and Touchscreen.

1. Deploy the coordinated release workflows and their pinned shared actions.
2. Set up `main` and `develop` in the distribution, Platform and component
   repositories. Package Feed uses its protected `main` branch for
   orchestration and shared tooling.
3. Protect the branches according to [Repository protection](../../development/repository-protection.md).
   Preserve the upstream branches in forks and the reviewed `develop` →
   `main` promotion path. Do not require a new status before its workflow
   is available. Enable the `release/candidate-ready` check only after the
   readiness workflow and finalizer are deployed to protected `main`. Do not
   require the promotion branch to be up to date; a promotion preserves the
   complete approved `develop` tree.
4. Confirm that the workflow definitions on each protected branch are the
   intended revision. Update the caller's pinned reference when deploying a
   shared workflow or publisher change.

## 2. Configure the release GitHub App

Create and install a private GitHub App on all participating repositories.
The coordinated workflows require these repository permissions:

| Permission | Purpose |
| --- | --- |
| Actions: read and write | Read verified runs and artifacts; dispatch selected workflows |
| Contents: read and write | Read source and draft assets; create approved releases, tags, and request references |
| Pull requests: read and write | Read release changes and create reviewed integration/promotion PRs |
| Environments: read | Verify the dependency review protection |

GitHub requires push-authorized Contents access for draft release visibility.
The workflows mint scoped installation tokens for their individual tasks rather
than sharing a long-lived personal token. OAuth user authorization, device
flow and webhooks are not needed by this automation.

In GitHub's App credentials, generate a private key and securely save the
PEM file. Configure the following in the orchestration repositories
(K2 Unlocked and Package Feed):

- Repository variable `K2_RELEASE_APP_ID`: the numeric App ID.
- Environment secret `K2_RELEASE_APP_PRIVATE_KEY`: the PEM contents in
  `release-orchestration`.

The protected environment must be limited to `main`. Do not put the private
key in source code, an ordinary workflow variable, a repository-wide secret,
or documentation. Some optional component publication workflows use the same
secret in their own protected environment; configure them if you intend to
use those paths.

## 3. Configure GitHub Actions environments

In each relevant repository, open **Settings → Environments**.

| Repository | Environment | Configuration |
| --- | --- | --- |
| K2 Unlocked | `release-orchestration` | Restrict to `main`; store the App key; no routine reviewer so automatic finalization can run. |
| Package Feed | `release-orchestration` | Restrict to `main`; store the App key; no routine reviewer. |
| Package Feed | `release-dependencies` | Require an authorized reviewer. Allow self-review if the release engineer is also the reviewer. |
| Package Feed | `package-signing` | Store the private APK signing key; restrict signing to the trusted release workflow branch. |
| K2 Unlocked and Package Feed | `github-pages` | Restrict deployment to `main` in each repository. |

The dependency review environment is the required human approval before APK
generation. Do not remove its reviewer requirement or replace it with a
routine approval in the orchestration environment.

## 4. Configure the APK signing key

Use the approved APK signing key for all three release channels. Store its
private part as the secret `APK_SIGNING_PRIVATE_KEY` in the required
repositories or environments.

| Repository | Environment | Purpose |
| --- | --- | --- |
| Package Feed | `package-signing` and `release-orchestration` | Sign the APK repository during preparation and testing firmware metadata during Pages deployment. |
| K2 Unlocked | `github-pages` | Sign stable firmware metadata during Pages deployment. |

Once firmware qualifies for a channel on a site, that site’s deployment
requires this secret even if only the APK feed changed.

Verify that the public key in K2 Unlocked, `config/k2-unlocked.rsa.pub`, matches
the approved fingerprint in `config/apk-feeds.json`. The channel registries
must use this same public key pin. Keep the private key out of repositories
and release artifacts.

An initial empty channel is valid. Do not erase an existing channel or
rotate the signing key as part of routine release preparation.

## 5. Set initial versions

Configure the owner-selected initial semantic versions under **Settings →
Secrets and variables → Actions → Variables**.

| Repository | Variable | Value |
| --- | --- | --- |
| K2 Unlocked and each application component | `K2_INITIAL_VERSION` | Initial numeric version, such as `0.1.0` |
| Platform Services | `K2_INITIAL_VERSION` | Initial aggregate version |
| Platform Services | `K2_INITIAL_SERVICE_VERSIONS` | JSON map of exact service names to initial numeric versions |
| Platform | `K2_INITIAL_PLATFORM_VERSION` | Initial Platform version |
| Platform | `K2_INITIAL_KERNEL_VERSION` | Initial kernel version |
| Platform | `K2_INITIAL_COMPATIBILITY_VERSION` | Initial Compatibility Check version |

See [Platform Services preparation](../workflow-options.md#platform-services-preparation)
for a complete example of the service map. The shared actions compute later
versions from the repository history. Do not increment these initial variables
for each release.

## 6. Configure GitHub Pages

Stable and testing distribution metadata and APK repositories use separate
GitHub Pages sites.

| Site | Repository | Custom domain |
| --- | --- | --- |
| Stable APKs and firmware metadata | K2 Unlocked | `k2unlocked.org` |
| Alpha and beta APKs and firmware metadata | Package Feed | `dev.k2unlocked.org` |

Select **GitHub Actions** as the Pages build and deployment source in each
repository. Configure and verify the custom domains independently. For the
testing subdomain, the DNS CNAME record `dev` points to
`carmanspb.github.io`. Enable HTTPS once GitHub has verified the domain and
provisioned its certificate.

Optional Discord announcements use a separate webhook for each Pages site.
In each repository's `github-pages` environment, create the secret
`DISCORD_RELEASE_WEBHOOK`: use the stable Discord channel in K2 Unlocked
and the testing channel in Package Feed. The workflows send a notice only
after a successful Pages deployment changes the current firmware or package
distribution. An absent secret skips the notice; notification failure does not
undo the website deployment or trigger an automatic retry.

After successful alpha or beta distribution preparation, edit and publish the
prerelease draft in GitHub, then manually dispatch testing Pages, including
the reviewed development website. For stable full firmware, publish the verified
GitHub draft directly before dispatching stable Pages manually. Do not configure testing Pages to
replace the stable site.

## 7. Verify the setup

Before the first release, confirm:

- All required initial versions are configured.
- The release App is installed on the expected repositories.
- The dependency approval environment has an authorized reviewer.
- The signing key and public key fingerprint match.
- Protected branch workflows and Pages environments are configured.
- No previous release request is active.

Run the [release pipeline validation guide](release-test-run.md) to exercise
the configured release workflows. Then use [Release K2 Unlocked](../release.md)
for the everyday release steps.
