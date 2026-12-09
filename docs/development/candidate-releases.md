# Assemble a release candidate

The **02 Assemble selected firmware candidate** workflow validates a signed APK
feed and optionally assembles complete firmware on K2 Unlocked `develop`.
It consumes verified CI artifacts before their GitHub Releases are published.
Start with [Prepare a coordinated release](release-orchestration.md) for the
maintainer workflow and its manual approval steps.

The release coordinator starts **Propose selected release candidate** on `main`.
That workflow proposes `config/release-candidate.json` together with
the matching checksum-pinned feed entry in `config/apk-feeds.json`. The candidate
selection records these fields.

| Field | Meaning |
| --- | --- |
| `schema_version` | `1` |
| `channel` | `alpha`, `beta`, or `stable` |
| `version` | Optional assertion for an expected firmware version; normal coordinated releases omit it |
| `full_firmware` | Whether to pack and validate a complete firmware image |
| `platform.version` | Selected Platform version |
| `platform.source` | Verified Platform preparation run and artifact descriptor |
| `platform.release_tag` | Published Platform tag to reuse instead of a preparation artifact |
| `feed.release_tag` | Proposed feed snapshot selected in the APK registry |
| `feed.bundle_sha256` | Signed feed bundle checksum matching the registry |
| `feed.source` | Verified Package Feed preparation run and artifact descriptor |
| `prepared_inputs` | Immutable artifact from the trusted main proposal containing all verified assembly inputs |
| `orchestration` | Coordinator run ID and workflow commit for an active release request |

Each artifact descriptor records its repository, branch, source commit, workflow
path, run ID, artifact ID, and ZIP SHA-256. A separate `workflow_commit` identifies
the workflow revision when stable preparation builds its verified develop
promotion source. The shared retrieval helper checks the workflow outcome, source
ancestry, artifact identity, archive paths, and checksums. Newly selected source
artifacts also record the successful run attempt. Retrieval verifies the
artifact's successful emitting job in that attempt. A later failed rerun cannot
replace those frozen successful inputs. Main proposal
checkpoints retain their verified input artifact across proposal retries.

## Configure preparation access

Install the release GitHub App for the distribution, Platform, and Package Feed.
Set `K2_RELEASE_APP_ID` as a repository variable and
`K2_RELEASE_APP_PRIVATE_KEY` as an environment secret in
`release-orchestration`. Restrict that environment to protected `main`; it needs
no routine reviewer because dependency approval has its own environment. Candidate verification needs
Actions, contents, and pull request read access on Platform and Feed. The
separate PR job requests contents and pull request write access only on the
distribution. Its App-authenticated push allows normal PR checks and the
post-merge assembly workflow to run.

The proposal workflow verifies the exact artifact identities, checksums,
complete package inventory, APK signatures, selected channel, and Platform
rootfs before requesting write access. It preserves the approved public key
and rejects a feed snapshot rollback. An identical pending proposal is reused;
a different pending candidate or legacy feed approval PR blocks another.
The proposal preserves the verified payloads as `candidate-assembly-inputs`
and records their immutable artifact descriptor in the integration PR. Develop
assembly downloads this distribution-owned artifact with its read-only Actions
token, without the cross-repository App key. Retries restore the verified proposal
checkpoint and retain the same input artifact IDs. A develop advance that changes
either feed configuration file requires fresh preparation; unrelated code changes
can proceed against the recorded configuration baseline.

## Calculate the firmware version

The firmware version is calculated after the integration PR merges into
`develop`, using the pinned Git Semantic Version action on that actual commit.
The channel action allocates the alpha or beta sequence. Set the distribution's
`K2_INITIAL_VERSION` variable once during migration, before a stable tag exists.
The explicit candidate `version` field remains available as an assertion; it
must match the calculated result.

Component-only updates validate APK installation without allocating a new
firmware version. Full firmware assembly records its selected version, actual
source commit, and exact candidate file checksum in `release-identity.json`.
The `firmware-candidate` artifact also contains generated distribution notes for
combination with the selected component notes during final publication.

A coordinated request has an automatic `repo/release-request-<run-id>` reference
pointing to its coordinator workflow commit. The coordinator owns this reference
until completion or cancellation. After it is removed, later maintenance
changes do not rebuild that completed candidate automatically. This reference
adds no source commits and needs no separate review or merge.

## Review and assemble

1. Review the dependency map in Package Feed before approving APK generation.
2. Review and merge the proposed feed and candidate selection into `develop`.
3. Check **02 Assemble selected firmware candidate**. For a component update, it
   validates package installation against the selected Platform. For a full
   release, it stages the root filesystem, validates it, packs the slot image,
   and bundles the installer using the existing firmware packer.
4. Inspect the `firmware-candidate` artifact and integration results before
   approving promotion or final release publication.

Alpha and beta Platform preparations use `develop`. Stable preparations use
`main`. Alpha and beta component updates can reuse an existing stable Platform
without rebuilding it. Only the newest Platform major receives feed updates;
older major entries remain unchanged.
The workflow checks that the signed feed is selected in the reviewed registry.
Package signature verification and the approved public signing key apply during
installation into the staged root filesystem.

The artifact contains `assembly-inputs.json` with the actual input file hashes
and `candidate-selection.json` with the exact preparation artifact descriptors.
Full firmware artifacts also include the ZIP, its checksum, and rootfs and slot
validation receipts. Publication uses these records to select the same prepared
assets, including reused Compatibility Check files.

## Reuse the firmware packer

The candidate workflow invokes the shared local
`assemble-firmware` action. It caches the pinned Bootlin toolchain download and
verifies its SHA-256 on every use. Platform and component preparation workflows
own their respective layer and payload reuse.

## Publish

After a successful candidate assembly, alpha and beta GitHub Releases remain
drafts. Stable publication follows approved `develop` to `main` promotion.
Deploy the public feed with the separate manual **04 Deploy GitHub Pages** action
on `main` after the stable release is ready.


## Recover expired Platform inputs

If a selected Platform CI artifact has expired, the main proposal verifies the
selected signed Feed before using it as recovery authority. It retrieves only
the exact Platform version's durable release or draft, checks its source
ancestry and full asset checksums, and verifies the signed Feed's rootfs hash.
The main job uses a separate Platform-scoped token for draft reads; develop
assembly still receives only the verified distribution-owned artifact.

Permission failures, source mismatches, and corrupt assets fail verification.
They do not authorize a fallback to another version or a rebuild. Normal
available CI inputs continue to use their selected artifact IDs.
