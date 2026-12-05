# Release notes

Use this guide to prepare release notes for printer owners. Include only
features, improvements, bug fixes, and breaking changes that ship in the
release. The full changelog provides the development history separately.

## Configure GitHub

Create the primary labels defined in the [PR policy](pull-requests.md#user-facing-release-notes)
in each participating K2 Unlocked repository. The repository owner or an
authorized maintainer can create missing labels in GitHub's label settings.
Preserve existing labels and their meanings. Before applying an included
label, remove any conflicting excluded classification label.

Use [release.yml](../../.github/release.yml) as the GitHub configuration.
Copy it into the `.github/` directory of participating component repositories
through their normal PR process, respecting upstream requirements in forks.

The configuration includes only the four user-facing categories, with breaking
changes first. It excludes internal labels and promotion PRs. There is no
catch-all category. An unlabeled PR must be reviewed rather than automatically
described as a user-facing change.

## Prepare a release

1. Identify the previous release tag and the exact version being released.
   For distribution releases, identify the component versions actually included
   in the assembled release and compare them with the prior distribution release.
2. Review merged PRs in that range and correct missing or inaccurate
   classifications before generating notes. Exclude promotion PRs and internal
   changes. Check that each title describes an actual user-facing result.
3. Generate release notes in the GitHub release draft using the previous tag.
   See [GitHub's generated release notes documentation](https://docs.github.com/en/repositories/releasing-projects-on-github/automatically-generated-release-notes).
   Native generation covers the current repository, not component repositories.
   When preparing a distribution release, also include relevant changes from
   the component release ranges identified in step 1; link to their PRs and
   deduplicate changes already represented by distribution integration PRs.
4. Use the [release notes template](../../.github/release-notes-template.md)
   to arrange the draft. Add one or two sentences under **Highlights** that
   explain the value of the release and who benefits. For breaking changes,
   add the required migration or upgrade action from the PR details.
5. Remove empty categories, placeholders, redundant entries, and internal
   development details. Preserve relevant PR links and the full changelog
   comparison link. Do not invent benefits or claim unverified hardware,
   compatibility, or performance results.
6. Confirm that the draft covers the user-facing changes in the shipped
   versions, includes all required upgrade actions, and omits changes not in
   the release. Leave publication to the owner.

GitHub generates the categorized PR entries and comparison link. It does not
write the Highlights summary or synthesize migration instructions. The Markdown
template is for this editorial pass; it is not an automatically loaded GitHub
release template.
