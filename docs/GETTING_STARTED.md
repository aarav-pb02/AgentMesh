# Getting started

[Project guide](../README.md) · [Documentation index](INDEX.md)


AgentMesh needs one host and at least one registered worker for real tasks. The built-in demo creates simulated workers instead, so it is the safest first run.

1. Follow [host installation](HOST_SETUP.md). Keep the existing `.env` and database when updating.
2. Open the URL printed by the launcher. **Launch demo** uses simulated workers; **Create project** creates a regular project.
3. Enter the host's deployment token locally. A new regular project includes four draft starter tasks; review or replace them before starting.
4. Save the private project access file from Connections. It reopens this project; it is not a worker profile.
5. In demo mode, select **Start project**, then simulate quota or network failure. These controls do not call a provider.
6. For real work, follow [worker setup](WORKER_SETUP.md) using manual mode first. Check that the worker appears online.
7. Review capabilities, task dependencies, repository and request caps before enabling an automated worker. Automated registration on a running project can immediately launch paid work.
8. Workers report results for host review. Only host approval changes a real task from `review` to `completed` and releases dependents.

Use [troubleshooting](troubleshooting/README.md) for errors. The [two-device guide](MULTI_DEVICE_SETUP.md) covers the laptop/desktop arrangement. [WORKING.md](../WORKING.md) explains each internal step.
