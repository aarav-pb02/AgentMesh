"""Compare HTTP and WebSocket authentication without registering or invoking workers."""
import asyncio
import json
import re
from urllib.parse import urlsplit, urlunsplit

import httpx
from websockets.asyncio.client import connect

from connector.session import ConnectorError


def safe_reason(value, key):
    return re.sub(r"[\x00-\x1f\x7f]", " ", str(value).replace(key, "[redacted]"))[:500]


async def check_connection(url, project, key, display=print):
    address = urlsplit(url)
    base = urlunsplit(("https" if address.scheme == "wss" else "http", address.netloc, "", "", ""))
    path = f"/api/v1/projects/{project}"
    display("Connector protocol: 1")
    display(f"Host: {base}; project: {project}")
    async with httpx.AsyncClient(timeout=6, trust_env=False) as http:
        response = await http.get(base + path + "/access", headers={"Authorization": "Bearer " + key})
        if response.status_code == 404:
            raise ConnectorError("The host does not expose access verification. Update and restart the backend before retrying.", retryable=False)
        if response.status_code != 200:
            try:
                error = response.json()
            except ValueError:
                error = {}
            code = error.get("code", "http_rejected")
            detail = safe_reason(error.get("detail", "Access verification failed."), key)
            raise ConnectorError(f"HTTP authentication rejected [{code}]: {detail}", retryable=False)
        identity = response.json()
        if identity.get("protocol_version") != 1 or identity.get("project_id") != str(project):
            raise ConnectorError("The host access protocol or project identity does not match this connector.", retryable=False)
        display(f"HTTP authentication passed: participant {identity['participant_id']} ({identity['role']}).")
    async with connect(url, proxy=None, max_size=4_000_000, open_timeout=6, close_timeout=2) as stream:
        await stream.send(json.dumps({"key": key}))
        async with asyncio.timeout(8):
            while True:
                event = json.loads(await stream.recv())
                if event.get("type") == "error":
                    reason = safe_reason(event.get("error", "WebSocket authentication rejected."), key)
                    raise ConnectorError(f"WebSocket authentication rejected [{event.get('code', 'unknown')}]: {reason}", retryable=False)
                if event.get("type") == "snapshot":
                    seat = event["data"]["participant"]
                    if seat["id"] != identity["participant_id"] or event["data"]["id"] != str(project):
                        raise ConnectorError("HTTP and WebSocket participant identities differ. Check the host address.", retryable=False)
                    break
    display("WebSocket authentication passed for the same participant and project.")
    display("Profile validated locally. No worker was registered and no AI was invoked.")
    return identity
