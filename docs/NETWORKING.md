# Networking

[Project guide](../README.md) · [Documentation index](INDEX.md)


The host binds to loopback by default. The launcher and server reject wildcard/public IPv4 bind addresses. For trusted LAN use, bind explicitly to the active private IPv4 address and use the actual printed port. Wi-Fi and Ethernet can communicate when the router bridges them; guest networks or access-point isolation may prevent this.

```powershell
ipconfig
Test-NetConnection -ComputerName 192.168.1.23 -Port 8000
Invoke-RestMethod http://192.168.1.23:8000/health
```

Expected health result: `status` is `ok`. A healthy HTTP endpoint alone does not prove that project authentication, WebSocket registration or a provider works. Run the connector's `--check` flow next; it compares HTTP and WebSocket identities on the same host/project.

| Transport | Endpoint | Purpose |
| --- | --- | --- |
| HTTP | `/`, `/assets/*` | Dashboard/build assets |
| HTTP | `/health`, `/api/v1/instance` | Readiness and managed-process identity |
| HTTP | `/api/v1/projects/*` | Project joins, access, plans and host controls |
| WebSocket | `/api/v1/projects/{id}/live` | Project snapshots, replay and worker commands |
| WebSocket | `/ws` | Original independent room-chat protocol |
| Local stdio | Child provider process | Codex/Claude streams or Antigravity ACP; not a LAN endpoint |

No router port forwarding or automatic firewall changes are part of setup. If local network policy blocks access, have the device owner review the specific private-network rule. Do not disable the firewall. The current server is single-process; multiple Uvicorn workers would split in-memory subscriptions and registrations and are unsupported.

Plain LAN HTTP/WS is unencrypted. Trusted-network restriction reduces exposure but does not provide transport confidentiality. [Security limits](../SECURITY.md).
