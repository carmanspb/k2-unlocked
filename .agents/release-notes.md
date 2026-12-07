# Release notes workflow

Write for printer owners and users, not developers. Include only user-facing changes
that ship in the release: breaking changes, features, improvements, and bug fixes.

1. Identify the previous and target release versions. For distribution
   releases, identify the actual shipped component versions and compare
   them with those in the previous distribution release.
2. Review merged PRs in these ranges against [PR classification](pr-writing.md#classify).
   Correct missing or inaccurate labels and titles when authorized.
   Exclude internal changes and promotion PRs.
3. The shared release-notes action generates categorized notes for the released repository against the previous stable tag (or an explicit starting tag). For distribution releases, include applicable component PRs,
   link them, and deduplicate integration PRs that describe the same outcome.
4. Arrange the draft using the [release notes template](https://github.com/carmanspb/k2-unlocked-package-feed/blob/main/.github/actions/release-notes/template.md).
   Add a one- or two-sentence Highlights summary of the release's practical
   value and who benefits. For breaking changes, include the required upgrade
   actions and migration links.
5. Remove empty sections, placeholders, internal details, and redundant
   entries. Keep the full changelog link; include relevant cross-component references where useful.
   Translate technical changes into concise, evidence-backed user benefits;
   do not invent supported hardware, performance gains, or capabilities.
6. Verify the draft against the shipped versions and required upgrade actions.
   Leave publication to the owner unless explicitly authorized.

The shared action generates categories and PR entries. Highlights and migration instructions remain an editorial responsibility.

## Label setup

Use the labels in [PR writing](pr-writing.md#classify) and the shared
[release configuration](../.github/release.yml) in participating repositories,
respecting upstream rules in forks. Create missing labels only with appropriate
authorization. Preserve existing label meanings. There is no catch-all
release category; review unclassified PRs instead of surfacing them automatically.
