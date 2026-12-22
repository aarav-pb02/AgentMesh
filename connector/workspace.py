"""Local, version-separated Git worktrees. Network fetch is operator-controlled."""
import asyncio
import os
from pathlib import Path
import re
from uuid import UUID


class WorkspaceError(Exception):
    pass


async def git(repo: Path, *args: str) -> str:
    platform_options = ("-c", "core.longpaths=true") if os.name == "nt" else ()
    process = await asyncio.create_subprocess_exec(
        "git", "-c", "core.hooksPath=NUL" if os.name == "nt" else "core.hooksPath=/dev/null",
        *platform_options, "-C", str(repo), *args,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
    )
    output, error = await process.communicate()
    if process.returncode:
        diagnostic = error.decode("utf-8", "replace").strip()
        raise WorkspaceError(re.sub(r"(https?://)[^/\s@]+@", r"\1[redacted]@", diagnostic))
    return output.decode("utf-8", "replace").strip()


class Worktrees:
    def __init__(self, repository: Path, root: Path, project: str, *, fetch_origin=False):
        self.repository = repository.resolve(strict=True)
        self.project = UUID(project)
        self.root = root.resolve() / self.project.hex[:16]
        self.root.mkdir(parents=True, exist_ok=True)
        if self.root.resolve() != self.root:
            raise WorkspaceError("The project worktree root cannot be a symlink.")
        self.lock = asyncio.Lock()
        self.fetch_origin = fetch_origin

    async def sync(self):
        """Fetch only the origin already configured by the local operator."""
        await git(self.repository, "fetch", "--no-tags", "origin")

    async def verify(self, path, task):
        identifier, version = UUID(task["id"]), int(task["version"])
        expected = self.root / f"{identifier.hex[:16]}-v{version}"
        branch = f"agentmesh/{self.project}/{identifier}-v{version}"
        if path != expected or path.resolve(strict=True) != expected:
            raise WorkspaceError("Workspace path no longer matches the assignment.")
        if await git(path, "branch", "--show-current") != branch:
            raise WorkspaceError("Workspace branch no longer matches the assignment.")
        if Path(await git(path, "rev-parse", "--show-toplevel")).resolve() != path:
            raise WorkspaceError("Existing directory is not an isolated worktree.")
        args = ("rev-parse", "--path-format=absolute", "--git-common-dir")
        if Path(await git(path, *args)).resolve() != Path(await git(self.repository, *args)).resolve():
            raise WorkspaceError("Workspace belongs to a different repository.")

    def claim_invocation(self, task):
        """Reserve one provider invocation per assignment version on this device."""
        identifier = UUID(task["id"])
        marker = self.root / f"{identifier.hex[:16]}-v{int(task['version'])}.started"
        try:
            with marker.open("x", encoding="utf-8") as stream:
                stream.write(str(identifier))
        except FileExistsError:
            raise WorkspaceError("This assignment version already invoked a provider. Review its local work before retrying.") from None

    async def prepare(self, task):
        identifier, version = UUID(task["id"]), int(task["version"])
        branch = f"agentmesh/{self.project}/{identifier}-v{version}"
        # Keep filesystem paths short on Windows while retaining UUIDs in Git refs.
        path = self.root / f"{identifier.hex[:16]}-v{version}"
        async with self.lock:
            if path.exists():
                await self.verify(path, task)
                return path
            checkpoint = task.get("checkpoint") or {}
            commit = checkpoint.get("commit")
            base = commit or "HEAD"
            if commit:
                try:
                    object_type = await git(self.repository, "cat-file", "-t", commit)
                except WorkspaceError:
                    if self.fetch_origin:
                        await self.sync()
                    try:
                        object_type = await git(self.repository, "cat-file", "-t", commit)
                    except WorkspaceError:
                        raise WorkspaceError("Checkpoint commit is missing locally. Fetch the authorized task branch before retrying.") from None
                if object_type != "commit":
                    raise WorkspaceError("The checkpoint reference does not identify a commit.")
            await git(self.repository, "worktree", "add", "-b", branch, str(path), base)
        return path

    async def checkpoint(self, path):
        branch = await git(path, "branch", "--show-current")
        commit = await git(path, "rev-parse", "HEAD")
        tracked = await git(path, "diff", "--name-only", "HEAD")
        untracked = await git(path, "ls-files", "--others", "--exclude-standard")
        conflicts = await git(path, "diff", "--name-only", "--diff-filter=U")
        shared_refs = await git(path, "branch", "-r", "--contains", commit)
        files = sorted(set(tracked.splitlines() + untracked.splitlines()))
        scope = "uncommitted" if files else "remote_tracking" if shared_refs else "local"
        result = {"branch": branch, "commit": commit, "commit_scope": scope,
                  "files": [name[:200] for name in files[:25]]}
        if conflicts:
            result["blockers"] = ("Git reports unresolved conflicts: " + conflicts.replace("\n", ", "))[:600]
        return result

    async def commit_staged(self, path, message):
        if not message.strip() or len(message) > 180:
            raise WorkspaceError("Use a checkpoint commit message of 1–180 characters.")
        if not await git(path, "diff", "--cached", "--name-only"):
            raise WorkspaceError("Stage the reviewed files with git add before committing.")
        await git(path, "commit", "-m", message)
        return await self.checkpoint(path)
