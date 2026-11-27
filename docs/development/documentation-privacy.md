# Documentation privacy and portability

Project documentation must be safe to publish and usable on another developer's machine. Apply this policy while the repository is private as well as public, including README files, agent instructions, contributing guides, examples, PR bodies/comments, screenshots, logs, build records, generated documentation, and release artifacts.

## Exclude personal and account-bound data

Do not include:

- Personal names, email/contact information, personal account IDs, or account-specific context that is unnecessary to the project instructions.
- Creality account usernames/emails, user IDs, account-to-printer bindings, profile data, pairing/QR codes, or login/session details. Financial, payment-card, banking, and credit-account information is also excluded.
- Developer-PC absolute paths, home-directory names, local workspace names, private hostnames, printer LAN addresses, or local network details.
- Passwords, API/access tokens, private/signing keys, cookies, authentication headers, pairing codes, account-binding data, private certificates, or other account-bound credential material. Do not include truncated or encoded copies either.
- Actual printer serials, MAC addresses, unique device IDs, private calibration/configuration dumps, account files, or backups. Hashing a personal/device identifier does not automatically make it safe to publish.

Document field names and preservation requirements without recording their real values. Generic Creality configuration field names can be documented; a user's account file or its values cannot. Never paste raw terminal output, environment dumps, or API responses into documentation or a PR. Extract only the required sanitized facts. Check screenshot content and metadata, including paths, QR codes, and account information in surrounding UI. Audit repository material without collecting private account files just to prove that they were excluded.

## Use portable references

- Link to repository files with relative paths. Use commands relative to the repository root, or clearly defined variables such as `${PROJECT_ROOT}` and `${BUILD_DIR}`. Never document the absolute location used on an individual PC.
- Use unmistakable placeholders such as `<PRINTER_HOST>`, `<DEVICE_SERIAL>`, and `<REDACTED>`. Placeholders must not contain a real account/device value. Do not substitute an invented credential that might be mistaken for working access.
- Discover deployment-specific metadata at runtime, such as the current repository name and ruleset ID, rather than embedding a developer account or installation ID in a reusable guide.
- Label required absolute target paths as **printer filesystem paths** or **build-container paths**. Platform paths such as `/mnt/UDISK`, `/rom`, and `/dev/ttyS2` describe the product; they are not permission to include a developer-PC path.

Public project/source URLs, upstream commit IDs, release versions, distributable-artifact checksums, and non-unique hardware model/board identifiers are appropriate provenance. Required license attribution remains intact. GitHub account routing belongs in necessary configuration such as `CODEOWNERS`; avoid repeating personal handles in prose. These exceptions do not permit credentials, private account data, or unrelated personal details.

## Review before committing or publishing

Inspect the complete staged diff and any attached/generated files for personal data, local paths, network/device identifiers, secrets, and hidden metadata. Automated pattern checks help but do not replace reading the content. `.gitignore` is a convenience, not a privacy control. Keep raw evidence outside the repository and publish a sanitized summary with hardware/firmware scope and verification results.

If protected data is found, remove it from the proposed change and report the affected location without repeating the value. If it was already published, notify the owner; deleting a line does not remove it from Git history, PRs, logs, or artifacts. Credential revocation/rotation and any history cleanup require a separate owner-coordinated response. Never silently rewrite repository history.
