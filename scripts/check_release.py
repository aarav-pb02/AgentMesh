"""Check public docs, local links, example schemas and obvious secret/path mistakes.

This is a bounded release aid, not a full secret detector or security audit.
It intentionally never prints matching credential contents.
"""
from pathlib import Path
import json
import posixpath
import re
import subprocess
import sys
from urllib.parse import unquote, urlsplit
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.models import RegisterDevice


def main():
    names = subprocess.check_output([
        "git", "-C", str(ROOT), "ls-files", "-z", "--cached", "--others", "--exclude-standard"
    ]).decode("utf-8").split("\0")
    names = {name for name in names if name and (ROOT / name).is_file()}
    failures = []
    links = diagrams = svg = examples = 0
    text_suffixes = {".md", ".py", ".ps1", ".json", ".ts", ".tsx", ".css", ".html", ".svg", ".txt", ".mjs", ".ini"}
    private_names = {".env", "host-access.json", "participant-access.json", "device.json"}
    known_credentials = re.compile(r"\b(?:ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}|sk-[A-Za-z0-9_-]{30,}|AIza[A-Za-z0-9_-]{30,})")
    personal_path = re.compile(r"(?:[A-Z]:[\\/]Users[\\/](?!<|USER|YOUR)[^\\/\s]+|/" + r"Users/(?!USER|YOUR)[^/\s]+)")
    for name in sorted(names):
        path = ROOT / name
        if path.name in private_names or path.suffix in {".sqlite3", ".db"} or name.startswith((".agentmesh/", ".venv/")):
            failures.append(f"Private runtime filename: {name}")
        if path.suffix not in text_suffixes and path.name not in {".gitignore", ".env.example", "LICENSE"}:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            failures.append(f"Non-UTF-8 public text: {name}")
            continue
        if known_credentials.search(text):
            failures.append(f"Possible credential; inspect privately: {name}")
        if personal_path.search(text):
            failures.append(f"Personal absolute path; inspect privately: {name}")
        if path.suffix == ".svg":
            ET.fromstring(text)
            svg += 1
        if name.startswith("examples/") and path.suffix == ".json":
            RegisterDevice.model_validate(json.loads(text))
            examples += 1
        if path.suffix != ".md":
            continue
        diagrams += len(re.findall(r"```mermaid\s*\n", text))
        prose = re.sub(r"```[^\n]*\n[\s\S]*?```|~~~[^\n]*\n[\s\S]*?~~~", "", text)
        for target in re.findall(r"\[[^\]]*\]\(([^)]+)\)", prose):
            target = target.strip().strip("<>")
            parsed = urlsplit(target)
            if parsed.scheme or target.startswith("//"):
                continue
            links += 1
            relative = unquote(parsed.path)
            dest = posixpath.normpath(posixpath.join(posixpath.dirname(name), relative)) if relative else name
            if dest not in names:
                failures.append(f"Missing/case-mismatched link: {name} -> {target}")
            elif parsed.fragment and dest.endswith(".md"):
                headings = re.findall(r"^#{1,6}\s+(.+)$", (ROOT / dest).read_text(encoding="utf-8"), re.M)
                anchors = {re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-") for heading in headings}
                if unquote(parsed.fragment) not in anchors:
                    failures.append(f"Missing heading: {name} -> {target}")
    for failure in failures:
        print(failure)
    print(f"Reviewed {len(names)} public files; {links} local links; {diagrams} Mermaid blocks; {svg} SVGs; {examples} profile example(s).")
    print("Mermaid grammar validation is a separate docs-assets.mjs --mermaid check.")
    if failures:
        raise SystemExit(1)
    print("Release checks passed. Pattern scanning is not proof that all secrets are absent.")


if __name__ == "__main__":
    main()
