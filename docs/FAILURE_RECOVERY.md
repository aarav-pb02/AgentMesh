# Failure detection and recovery

[Project guide](../README.md) · [Documentation index](INDEX.md)


The host's monitor ticks approximately once a second. Device and individual worker timestamps are refreshed through separate connector heartbeats (default every 10 seconds). Default warning is 30 seconds; offline/lease expiry is 60 seconds. Configure `0 < suspect_after < offline_after`. Accelerated browser tests use 1/3 seconds; those are test settings, not deployment defaults.

| Signal | Interpretation and action |
| --- | --- |
| Missing heartbeat | Liveness/connectivity warning, then offline and task lease expiry |
| Explicit `quota` | Worker marked quota-exhausted; task flagged and eligible replacement considered immediately |
| `budget` / `rate_limit` | Corresponding blocked availability; existing scheduling rules apply |
| Authentication/network/service/process/provider error | Worker blocked with a reported reason; task may be reassigned |
| Stale report/version/lease | Rejected; local workspace retained for human review |

Silence never proves provider credit exhaustion. Provider error classification uses recognized messages, not a balance API. Request caps are scheduling/invocation limits, not token or currency guarantees. Only Claude implements a provider monetary execution limit; unresolved charges conservatively retain the configured reservation. Quotas must be respected on every authorized account.

A flagged task keeps checkpoint metadata. An eligible replacement needs the full capability set, spare budget, no other active task and no prior try on the task; the host-marked worker is a fallback. The new assignment gets a new version. If no replacement qualifies, the task remains flagged/blocked until operator action. Automatic attempts stop at four. Agent recovery does not erase spent request counts.

The connector cancels replaced local runs and preserves old worktrees. Its durable start marker prevents reissuing the same provider invocation after reconnect. This is not an exactly-once distributed transaction: a provider may have done work or incurred charges before transport loss. Manual review and a new assignment version may be needed.

Mock/provider fixtures cover quota reports, missing heartbeats, stale ownership, worktree recovery and host fallback. Live provider failover and physical laptop disconnection are still acceptance work. [Diagrams](DIAGRAMS.md#failure-detection-and-recovery) · [Checkpoint limits](CHECKPOINTS.md).
