"""Read settings shared by both command-line programs."""

import os

from dotenv import load_dotenv


def read_token() -> str:
    load_dotenv()
    token = os.getenv("AGENTMESH_TOKEN", "")
    if len(token) < 24 or len(token) > 128 or not token.isascii() or not token.isalnum():
        raise ValueError("Set AGENTMESH_TOKEN to 24–128 ASCII letters or digits in .env or the environment.")
    return token
