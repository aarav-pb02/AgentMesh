# Git worktrees and collaboration

[Project guide](../README.md) · [Documentation index](INDEX.md)


Automated workers need an existing authorized Git repository with a commit. A profile's project repository label is not the local checkout path: pass `--repository` explicitly. `Worktrees.prepare` creates a branch `agentmesh/PROJECT_UUID/TASK_UUID-vN` and a short version-specific directory under `.agentmesh/worktrees/`. It verifies the directory, branch, Git top-level and common repository before execution.

Each worker's clone is independent. Checkpoint commits must be present locally. `--fetch-origin` allows the connector to fetch its already-configured origin if a checkpoint commit is missing; it does not configure Git credentials or publish anything. Manual fetch is often clearer:

```powershell
git -C C:\path\authorized-clone remote -v
git -C C:\path\authorized-clone fetch origin
git -C C:\path\authorized-clone cat-file -t COMMIT_ID
```

Replace paths and commit ID. Expected object type is `commit`. Do not use `git clean`, force checkout or reset as a recovery shortcut. Preserve uncommitted work in the original versioned worktree and resolve conflicts explicitly.

AgentMesh does not automatically merge parallel work, open PRs, publish branches or synchronize uncommitted files. Record integration dependencies and API contracts before tasks modify shared interfaces. Repository publication/merge is a separate reviewed action using normal authorized Git.

For this documentation release, `working_mesh` carries the ACP implementation and documentation commits. `main` remains unchanged and no merge/force push is part of publishing. [Contribution workflow](../CONTRIBUTING.md) · [checkpoint semantics](CHECKPOINTS.md).
