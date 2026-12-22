"""Prepare a local deployment token while preserving existing configuration."""
from pathlib import Path
import re
from secrets import token_hex


def main():
    target = Path(".env")
    if not target.exists():
        try:
            with target.open("x", encoding="utf-8") as stream:
                stream.write(Path(".env.example").read_text(encoding="utf-8").replace(
                    "AGENTMESH_TOKEN=", "AGENTMESH_TOKEN=" + token_hex(32), 1))
            return
        except FileExistsError:
            pass
    raw = target.read_bytes()
    match = re.search(rb"(?m)^(?:\xef\xbb\xbf)?[ \t]*AGENTMESH_TOKEN[ \t]*=([^\r\n]*)", raw)
    if match and not match.group(1).strip():
        target.write_bytes(raw[:match.start(1)] + token_hex(32).encode() + raw[match.end(1):])


if __name__ == "__main__":
    main()
