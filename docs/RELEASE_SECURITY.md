# Release privacy review

[README](../README.md) · [Security policy](../SECURITY.md) · [Engineering review](ENGINEERING_REVIEW.md)

## Scope and findings

- Reviewed 104 reachable historical file blobs before adding this release. Compared one known current local deployment-token value in memory; no matching occurrence was found. This bounded check did not enumerate every private participant credential or recover previously rotated values.
- No provider-token-pattern, personal Windows user-path or private runtime-filename finding appeared in those historical blobs. Two blobs contained conventional fixture/public no-reply email forms, rather than a newly discovered personal email exposure. Existing Git author attribution remains unchanged.
- Reviewed the complete pending public file set with the release checker for recognizable provider token patterns, personal absolute paths, forbidden runtime filenames, UTF-8 text, relative links, SVG syntax and profile schema. No unresolved finding remains after correcting a checker self-match. The final terminal run records file/link counts.
- Expanded ignore rules for environment variants, private access downloads, runtime profiles, SQLite/database files, logs, key files, virtual environments and worktrees. Existing frontend build/test output exclusions remain.
- Visually reviewed the new PNG: it shows only the isolated simulated dashboard and contains no revealed key, private participant file, personal path or terminal output. The GIFs and SVGs are original conceptual illustrations.
- No private database content, runtime configuration, provider credential store or sensitive conversation log is included in the release. Setup validation used a separate temporary directory/database.

## Limits and follow-up

This is a bounded pattern/content review, not a guarantee that all secrets are absent and not a penetration test. Unknown historical credentials, arbitrary encoded secrets and externally hosted assets are not exhaustively covered. A new vulnerability-database audit was not run. The older clean npm audit is historical only.

Any credential previously exposed outside Git still needs revocation/rotation even when this scan finds nothing. Use Connections for participant keys and invitations, and the provider account controls for provider/OAuth credentials. Do not rewrite history silently. No newly discovered credential required rotation during this review.

Public examples use placeholder IDs/paths and an illustrative LAN address. The host remains a trusted-LAN HTTP/WS prototype with the limitations in [SECURITY.md](../SECURITY.md).
