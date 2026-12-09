# Release orchestration

Choose the guide for the task you are performing.

## Perform a release

- [Release K2 Unlocked](release.md): Release Platform, one or more components,
  or full firmware on the stable, alpha or beta channel. Follow the workflow
  diagram, manual reviews, PR merges, finalization and APK repository deployment.
- [Release workflow inputs and controls](workflow-options.md): Complete
  reference for the workflow options, defaults and recovery inputs.

## Set up and test the release pipeline

For maintainers configuring the automation or validating changes to it:

- [Set up the release pipeline](setup/release-setup.md): Configure repositories,
  GitHub App permissions, review environments, initial versions, signing and
  GitHub Pages.
- [Test the release pipeline](setup/release-test-run.md): Exercise full and
  partial releases, build reuse, dependency approval, retry and deployment.

## Develop and troubleshoot release automation

- [Package releases and APK packaging](package-releases.md): Versioning,
  build reuse, application package ownership and dependencies.
- [Assemble a release candidate](candidate-releases.md): Verified release
  inputs, APK installation and firmware assembly.
- [Release finalization and recovery](release-finalization.md): Required release
  assets, publication and recovery of failed finalization.

Return to the [K2 Unlocked documentation index](../README.md).
