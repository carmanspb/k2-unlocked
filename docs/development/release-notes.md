# Release notes

Use this guide to prepare release notes for printer owners. Include only
features, improvements, bug fixes, and breaking changes that ship in the
release. The full changelog provides the development history separately.

## Shared release notes

Release workflows call the shared [release-notes action](https://github.com/carmanspb/k2-unlocked-package-feed/tree/main/.github/actions/release-notes).
No component needs its own template or copy of the action. The renderer uses
[conventional PR titles](../../.agents/pr-writing.md#title),
not GitHub labels. It includes all approved headings in drafts, even when empty,
and excludes internal changes and promotion PRs.

## Prepare a release

1. Identify the previous release tag and the exact version being released.
   For distribution releases, identify the component versions actually included
   in the assembled release and compare them with the prior distribution release.
2. Review merged PRs in that range and correct missing or inaccurate
   titles before generating notes. Exclude promotion PRs and internal
   changes. Check that each title describes an actual user-facing result.
3. The shared release-notes action generates categorized notes from the merged PRs in the release range. It covers the current repository, not component repositories.
   During distribution finalization, the coordinator reuses prepared distribution
   notes and the reviewed descriptions of changed component releases, grouped by
   component. It does not regenerate component notes from PR history.
4. Use the [release notes template](https://github.com/carmanspb/k2-unlocked-package-feed/blob/main/.github/actions/release-notes/template.md)
   to arrange the draft. Add one or two sentences under **Highlights** that
   explain the value of the release and who benefits. For breaking changes,
   add the required migration or upgrade action from the PR details.
5. Rearrange entries and remove empty categories, placeholders, redundant
   entries, and internal development details as needed. Keep the full changelog link and any relevant cross-component references. Do not invent benefits or claim unverified hardware,
   compatibility, or performance results.
6. Confirm that the draft covers the user-facing changes in the shipped
   versions, includes all required upgrade actions, and omits changes not in
   the release. Leave publication to the owner.

The shared action renders the Markdown template, including automatically categorized titles and the full changelog link. Supply highlights and migration instructions during the editorial review.

Edit application component draft descriptions directly before approving the
dependencies and merging the integration PR. Finalization preserves your edits
and reads them when composing the distribution release. Platform and final
distribution descriptions first appear during finalization; edit those directly
afterward if needed. Editing a component description after finalization does not
automatically update the distribution description. Markdown notes files remain
internal to CI and are not release attachments.
