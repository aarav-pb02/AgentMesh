"""Apply opt-in, provider-proposed file writes inside an assigned Git worktree."""
from pathlib import Path, PurePosixPath
import os
import re
import stat
from tempfile import NamedTemporaryFile

from pydantic import BaseModel, ConfigDict, Field

from connector.workspace import WorkspaceError

MAX_DOCUMENT = 64_000
SAFE_COMPONENT = re.compile(r"^[A-Za-z0-9._ -]{1,100}$")
WINDOWS_DEVICES = re.compile(r"^(?:con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\.|$)", re.I)
RESERVED = {".git", ".agentmesh", ".venv", "node_modules", ".ssh", ".aws", ".codex"}


class ProposedFile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str = Field(min_length=1, max_length=230)
    content: str = Field(max_length=24000)


class FileProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    summary: str = Field(min_length=1, max_length=3000)
    files: list[ProposedFile] = Field(max_length=12)
    blocked: bool


def _target(root, relative):
    parts = relative.split("/")
    if not parts or any(not SAFE_COMPONENT.fullmatch(part) or part in {".", ".."}
                       or part.endswith((" ", ".")) or WINDOWS_DEVICES.match(part)
                       or part.lower() in RESERVED or part.lower().startswith(".env") for part in parts):
        raise WorkspaceError("Provider proposed an invalid or protected file path.")
    if len(parts) > 1 and tuple(part.lower() for part in parts[:2]) == (".github", "workflows"):
        raise WorkspaceError("Provider-proposed changes cannot edit deployment workflows.")
    target = root.joinpath(*PurePosixPath(relative).parts)
    current = target
    while current != root:
        if current.is_symlink():
            raise WorkspaceError("Provider-proposed changes cannot follow links.")
        try:
            metadata = current.lstat()
        except FileNotFoundError:
            pass
        else:
            if getattr(metadata, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0):
                raise WorkspaceError("Provider-proposed changes cannot follow reparse points.")
        if current != target and current.exists() and not current.is_dir():
            raise WorkspaceError("A proposed parent path is not a directory.")
        current = current.parent
    if not target.resolve().is_relative_to(root) or (target.exists() and not target.is_file()):
        raise WorkspaceError("Provider-proposed changes must target regular files inside the worktree.")
    return target


def _replace(path, data, mode=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, prefix=".agentmesh-", delete=False) as temporary:
        temporary.write(data)
        name = Path(temporary.name)
    try:
        if mode is not None:
            name.chmod(mode)
        os.replace(name, path)
    finally:
        name.unlink(missing_ok=True)


def write_proposal(root: Path, proposal: FileProposal) -> list[str]:
    if proposal.blocked:
        raise WorkspaceError("The provider reported that the task is blocked.")
    resolved = root.resolve(strict=True)
    if resolved != root.absolute():
        raise WorkspaceError("The assignment root cannot be a link.")
    root = resolved
    planned = {}
    originals = {}
    size = 0
    for change in proposal.files:
        path = _target(root, change.path)
        key = str(path).casefold()
        if key in planned or any(parent.casefold() in planned for parent in map(str, path.parents)):
            raise WorkspaceError("Provider returned conflicting file paths.")
        data = change.content.encode("utf-8")
        size += len(data)
        if size > MAX_DOCUMENT:
            raise WorkspaceError("Provider-proposed changes exceed the byte limit.")
        planned[key] = (path, data)
    if any(str(parent).casefold() in planned for path, _ in planned.values() for parent in path.parents):
        raise WorkspaceError("Provider returned conflicting file paths.")
    for path, _ in planned.values():
        if path.is_file():
            metadata = path.stat()
            if metadata.st_size > MAX_DOCUMENT or metadata.st_nlink > 1:
                raise WorkspaceError("Provider-proposed changes cannot replace linked or oversized files.")
            originals[path] = (path.read_bytes(), stat.S_IMODE(metadata.st_mode))
    applied = []
    try:
        for path, data in planned.values():
            _replace(path, data, originals.get(path, (None, None))[1])
            applied.append(path)
    except OSError:
        for path in reversed(applied):
            if path in originals:
                _replace(path, *originals[path])
            else:
                path.unlink()
        raise
    return [str(path.relative_to(root).as_posix()) for path in applied]
