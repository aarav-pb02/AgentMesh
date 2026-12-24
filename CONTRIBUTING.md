# Contributing

[Project guide](README.md) · [Architecture](docs/ARCHITECTURE.md) · [Testing](docs/TESTING.md)

Use a focused branch. Preserve existing user work and never commit `.env`, access files, runtime databases or provider credentials. Use your own appropriate Git author identity; release maintenance in this repository uses the authorized `aarav-pb02` account. Do not copy another contributor's identity.

```powershell
git status --short
git switch -c docs-or-fix/describe-change
```

Describe the trigger, resulting behavior, verification and remaining limits in your PR. Keep provider changes separate from presentation work. New adapters need local executable discovery, sandbox/workspace restrictions, cancellation, sanitized failures, mocked streams and request-budget behavior. Live provider tests require explicit operator usage approval and must remain opt-in.

Run the checks in [TESTING.md](docs/TESTING.md). Documentation changes should pass `scripts/check_release.py`; UI changes need frontend tests/build and relevant browser checks. Preserve the Apache 2.0 license and existing attribution. Do not claim physical-device, live-provider or performance results from a mock.

Security reports follow [SECURITY.md](SECURITY.md). Do not post credentials or private logs in public issues. For documentation assets, prefer original SVGs and clearly labeled conceptual animations; the reproducible generator uses existing frontend dev dependencies, not application runtime additions.
