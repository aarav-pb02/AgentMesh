# Checkpoint persistence

[Project guide](../README.md) · [Documentation index](INDEX.md)


The connector reports completed/remaining work, branch, commit, scope, up to 25 filenames, tests, blockers, decisions and an optional pull-request URL. The host validates agent/task ownership, assignment version and lease before persisting the checkpoint in project state and an event in SQLite. Reports merge useful existing metadata rather than clearing every omitted field on completion.

| Scope | Meaning |
| --- | --- |
| `uncommitted` | Files differ from HEAD; the reported commit does not contain them |
| `local` | Clean commit exists locally; remote availability is not established |
| `remote_tracking` | A local remote-tracking ref contains the commit; this is not a fresh cross-device fetch proof |

The system does not upload arbitrary worktree contents as a checkpoint. An uncommitted local change cannot be reconstructed on a different device from its filename. Review and commit intended files, explicitly publish through normal Git, then fetch on the receiving clone. A missing commit fails safely rather than substituting an unrelated HEAD.

```text
/checkpoint Backend API implemented; unit tests pending.
/commit Backend Save reviewed API checkpoint
/link Backend https://github.com/OWNER/REPOSITORY/pull/NUMBER
/done Backend API implementation and tests ready for host review.
```

`/commit` commits only already-staged files; it does not stage, push or merge. The staged set needs human review. Git hooks are disabled for connector Git subprocesses. Provider-reported test text is a report, not independently executed server verification. [Git workflow](GIT_WORKFLOW.md) · [persistence diagram](DIAGRAMS.md#checkpoint-persistence).
