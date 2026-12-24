# Public examples

[Project guide](../README.md) · [Worker setup](../docs/WORKER_SETUP.md)

`manual-device.json` is a valid public profile containing fixed **example** UUIDs and no credentials. Do not reuse its IDs on multiple devices. Prefer `python -m connector --init .agentmesh/device.json` or the Connections download for fresh IDs. The generated profile starts manual; an automated mode can consume provider allowance when assigned work.

Private participant-access files are intentionally absent. Download a current access file from your own joined dashboard session and keep it outside Git. Configuration validation is included in `scripts/check_release.py`.
