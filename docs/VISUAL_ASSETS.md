# Visual assets and reproduction

[README](../README.md) · [Architecture](ARCHITECTURE.md) · [Testing](TESTING.md)

All new branding and conceptual illustrations are original repository assets under the existing project license. No third-party provider logos, external photos or fabricated provider screenshots are included. Navy, electric blue, purple and connected nodes provide a consistent identity. Static diagrams explain the same concepts if animations cannot load.

| Asset | Type / meaning |
| --- | --- |
| [Logo](assets/logos/agentmesh.svg) | Original connected-node mark |
| [Banner](assets/banner.svg) | Original technical wordmark/banner |
| [Network illustration](assets/diagrams/network.svg) | Static host-mediated architecture |
| [Setup workflow](assets/diagrams/setup.svg) | Static safe onboarding sequence |
| [Dashboard](assets/screenshots/dashboard-demo.png) | Real Chrome capture of the application's simulated demo and quota handoff, temporary database |
| [Network GIF](assets/animations/network.gif) | Conceptual authenticated host routing |
| [Assignment GIF](assets/animations/assignment.gif) | Conceptual assignment movement; no live provider |
| [Recovery GIF](assets/animations/recovery.gif) | Conceptual failure/checkpoint handoff; not measured recovery timing |
| [Collaboration GIF](assets/animations/collaboration.gif) | Conceptual frontend/backend contract exchange through host |

![Conceptual task assignment](assets/animations/assignment.gif)
![Conceptual failure recovery](assets/animations/recovery.gif)
![Conceptual collaboration](assets/animations/collaboration.gif)

The four GIFs each contain 16 frames and are about 0.26–0.27 MB. They were generated using the existing Playwright/Chrome development dependency and a small local palette/LZW encoder. Browser image decoding validated their dimensions. No runtime package was added.

```powershell
node scripts/docs-assets.mjs
```

Use `AGENTMESH_BROWSER_CHANNEL` for a different installed browser channel if needed; the generator defaults to Chrome. It never connects to a provider or the user's live dashboard.

To reproduce the real demo capture, first build the frontend, then configure the existing isolated browser test:

```powershell
$env:AGENTMESH_TEST_PYTHON = (Resolve-Path .venv\Scripts\python.exe).Path
$env:AGENTMESH_BROWSER_CHANNEL = 'chrome'
$env:AGENTMESH_E2E_SCREENSHOT = Join-Path (Resolve-Path docs/assets/screenshots).Path 'dashboard-demo.png'
npm.cmd --prefix frontend run test:browser -- --grep 'demo shows'
```

The screenshot is taken after the token-entry dialog closes; the operator inspected it for keys, personal paths and access controls before publication. No unredacted terminal screenshot or private project data is included. Do not capture your personal project or Connections page while a key is revealed.
