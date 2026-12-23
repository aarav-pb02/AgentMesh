"""Rotate local AgentMesh keys while preserving project and participant identities."""
import argparse
import json
import os
from pathlib import Path
import re
from secrets import token_hex, token_urlsafe
import sqlite3
import subprocess
from uuid import uuid4

from backend.store import digest


def private_directory(path):
    path.mkdir(mode=0o700, parents=True, exist_ok=False)
    if os.name == "nt":
        account = os.environ.get("USERDOMAIN", "") + "\\" + os.environ["USERNAME"]
        result = subprocess.run(["icacls.exe", str(path), "/inheritance:r", "/grant:r",
                                 account + ":(OI)(CI)F"], capture_output=True)
        if result.returncode:
            raise OSError("Could not restrict the credential directory to the current Windows user.")


def rotate(database, environment, output):
    original = environment.read_bytes()
    match = re.search(rb"(?m)^(?:\xef\xbb\xbf)?[ \t]*AGENTMESH_TOKEN[ \t]*=([^\r\n]*)", original)
    if not match:
        raise ValueError("The .env deployment token entry is missing.")
    private_directory(output)
    db = sqlite3.connect(database)
    try:
        with sqlite3.connect(output / "before-rotation.sqlite3") as backup:
            db.backup(backup)
        db.execute("BEGIN IMMEDIATE")
        project_rows = db.execute("SELECT id,state FROM projects").fetchall()
        invite_by_project = {}
        for identifier, _ in project_rows:
            invitation = token_urlsafe(24)
            invite_by_project[identifier] = invitation
            db.execute("UPDATE projects SET invite_hash=? WHERE id=?", (digest(invitation), identifier))
        credentials = []
        for old_hash, project, participant, name, role in db.execute(
                "SELECT key_hash,project,id,name,role FROM seats").fetchall():
            key = token_urlsafe(32)
            db.execute("UPDATE seats SET key_hash=? WHERE key_hash=?", (digest(key), old_hash))
            record = dict(key=key, project_id=project, participant_id=participant, name=name, role=role)
            if role == "host":
                record["invite"] = invite_by_project[project]
            filename = output / (participant + ".json")
            with filename.open("x", encoding="utf-8") as file:
                json.dump(record, file, indent=2)
            credentials.append(filename)
        replacement = original[:match.start(1)] + token_hex(32).encode() + original[match.end(1):]
        try:
            environment.write_bytes(replacement)
            db.commit()
        except BaseException:
            environment.write_bytes(original)
            db.rollback()
            raise
        return credentials
    finally:
        db.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=Path("agentmesh.sqlite3"))
    parser.add_argument("--environment", type=Path, default=Path(".env"))
    parser.add_argument("--server-stopped", action="store_true", required=True)
    args = parser.parse_args()
    if not args.database.is_file() or not args.environment.is_file():
        parser.error("The existing database and environment file must be present.")
    destination = Path(".agentmesh") / ("credentials-" + uuid4().hex[:12])
    files = rotate(args.database, args.environment, destination)
    print(f"Rotated deployment, invitation and {len(files)} participant keys.")
    print(f"New participant credentials are stored locally in {destination.resolve()}.")
    print("Keep these files private. Open the matching participant file locally to recover its dashboard session.")


if __name__ == "__main__":
    main()
