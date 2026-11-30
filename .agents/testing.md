# Testing changes

Verify every changed behavior. Run existing coverage and add or update tests where it misses the change.

- **Bug fixes** · Reproduce the failure where practical. Check that the regression test fails for the reported reason before the fix and passes afterward.
- **Behavior changes** · Assert observable outcomes and relevant edge cases or failures. Use mocks for dependencies and verify the behavior of the code under test.
- **Integration, configuration, and packaging** · Verify the affected contracts, resulting artifacts, and original scenario across components. For documentation, check links, examples, and factual claims.
- **Check integrity** · Preserve assertions, lint rules, and CI coverage when fixing failures. If a check itself needs to change, explain why and show that it still catches the regression. When a failure may predate the change, check the base with the same command and settings where practical.
- **Environments** · Keep automated, simulated, and live printer evidence distinct. Get task-specific authorization for live printer operations. Report blocked checks and what would unblock them.

## Coverage

Use the project's configured coverage report and meet its thresholds where defined. Review uncovered paths in changed code. Prioritize tests for regressions, failure handling, and behavior users rely on. Include relevant integration tests when a change crosses component boundaries. Report important paths that remain untested and why.

Run focused checks during development and after review fixes. Before opening or updating a PR, run affected test suites and the configured linters for each changed language and repository. Run relevant formatting, type, build, and CI checks. Rerun affected checks after integrating the target branch. Record commands, results, and material gaps under **Testing & Verification**.

Component guides should give a clean-checkout setup, a focused test command, the full suite, CI checks, and required fixtures or simulators.
