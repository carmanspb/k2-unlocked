# Prepare a coordinated release

Use **01 Prepare selected release** in the K2 Unlocked repository to release one
component, a combination of components, Platform, or complete firmware. This
procedure is for maintainers after the participating workflows and repository
settings have been deployed.

## Before you begin

- Install the release GitHub App in all participating repositories. Its
  installation needs Actions and contents write access, Environments read access
  for Feed dependency approval, and distribution pull request write access. Each
  job requests a narrower token for its own task.
- Set `K2_RELEASE_APP_ID` as a repository variable. Store
  `K2_RELEASE_APP_PRIVATE_KEY` in the `release-orchestration` environment, limited
  to trusted `main`. Do not add a routine reviewer to that environment.
- Configure Package Feed's `release-dependencies` environment with the dependency
  reviewers, and its `package-signing` environment with the signing key.
- Set the initial migration versions and create/protect the required `develop`
  and `main` branches. An initial develop branch can start at its approved main
  commit without a dummy source commit; subsequent stable source promotions use
  reviewed develop-to-main PRs. Preserve the fork repositories' upstream branches.
- Keep an approved, checksum-pinned feed in `config/apk-feeds.json` and its
  signing key pin. Stable preparation needs a stable package combination;
  a prerelease migration baseline cannot become stable merely by changing the
  requested channel.

See [candidate assembly](candidate-releases.md) for the input contract and
[repository protection](repository-protection.md) for settings rollout. Apply
new required status checks only after their workflows exist on the protected
branches.

## Select the release

1. Open **Actions → 01 Prepare selected release → Run workflow** and select `main`.
2. Choose `alpha`, `beta`, or `stable`. Alpha and beta use component `develop`
   branches; stable uses component `main` branches.
3. Select any component checkboxes, or **Check every component for changes**.
   Select **Prepare Platform changes** separately when needed.
4. Select **Assemble full firmware** to produce firmware as well as the selected
   updates. With no component or Platform selection, it reuses the approved
   signed feed and prepares firmware only when firmware inputs changed.
5. If you are approving a Platform major, select Platform and enter the exact
   major version, such as `2.0.0`. Leave the field empty for ordinary releases.
   Update `kernel/VERSION` through its normal reviewed source PR only when the
   kernel changes.
6. Run the workflow. Leave **Force rebuild** disabled for ordinary releases.

The workflow reads the approved baseline from distribution `main` for stable,
and `develop` for alpha/beta. It prepares only selected repositories, calculates
their versions, and retains all unselected versions. Each service can retain its
own version and payload. Changes to dependency declarations can update the feed
without creating another release of an unchanged component.

The selected feed targets the newest Platform major. An older major's registry
entry and final compatible packages remain available unchanged. Preparing a new
Platform major can use the previous feed as a verified reuse baseline without
updating that older major.

## Review dependencies and integrate

1. Follow the preparation run's summary link to **Prepare candidate APK feed**.
   Review the consolidated dependency map, exact component versions, Platform,
   and source/checksum records before approving `release-dependencies`.
2. After approval, Package Feed builds affected APKs, reuses unaffected packages,
   signs the repository, and automatically proposes the verified distribution
   integration PR. An unchanged signed feed needs no new APK generation or
   dependency approval; a firmware-only request proceeds to the proposal.
3. Review and merge that integration PR into `develop`. It records the exact
   feed selection and verified assembly input artifact.
4. Check **02 Assemble selected firmware candidate**. Component-only updates
   validate APK installation; full firmware requests also build and validate the
   firmware archive. Develop assembly uses the distribution's read-only token.

An entirely unchanged request finishes automatically without new versions,
APKs, integration PRs, or Releases. Selected troubleshooting builds can run
before that decision; they do not permit changing bytes at an existing version.

## Finalize and publish

After successful assembly, the coordinated finalizer creates alpha/beta draft
Releases with categorized notes and exact prepared assets. It leaves them as
drafts. For stable, review and merge the proposed `develop` to `main` promotion;
the finalizer verifies the matching assembly and publishes the selected releases,
optional firmware, and signed Feed. Unchanged source releases are skipped.

04 Deploy GitHub Pages with its separate manual action after the release is ready.
The coordinator and finalizer do not deploy Pages.

Confirm the published or draft asset checksums match the preparation and
assembly receipts. Check that unchanged services and Compatibility Check assets
retain their original identities, and that older major feed entries are intact.

## Resume interrupted preparation

Rerun the original coordinator run rather than starting a new request. The
baseline, source run handles, selected artifact IDs, and downstream dispatch
receipt are checkpointed. A request reference points to the trusted workflow
commit; it adds no source commits or history-sync merges.

A preparation failure keeps that request active. Inspect the linked source run
before rerunning its failed jobs. A missing dispatch response is deliberately
reported as ambiguous: inspect the target workflow and reconcile the accepted
run before repeating a POST. Do not delete an active request reference while a
release or integration is in progress.

Only one coordinated request can be active. To abandon one, cancel its running
workflows, close its pending integration/promotion PRs, and inspect its saved
receipts before removing its `repo/release-request-<run-id>` reference. Already
created draft Releases and assets remain available for review; cancellation does
not silently delete them. A completed request cannot reopen an integration PR.

Use [Validate coordinated releases](release-test-run.md) for the staged test run
and the expected build, reuse, approval, and publication evidence.
