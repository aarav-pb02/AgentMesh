# Participant connector authentication verification

Historical verification record. Use [current authentication](AUTHENTICATION.md) and [worker setup](WORKER_SETUP.md) for the maintained workflow. Addresses below are public examples.

## Confirmed issues

A participant key is minted by the project join endpoint, stored as a SHA-256 hash in SQLite, and returned to the joining browser. The connector must present the exact key to the same project on the same host. Worker permissions and device profile checks occur after authentication. A profile error cannot produce the authentication-envelope rejection.

The dashboard previously retained stale project data after an HTTP or WebSocket authentication failure. It also offered key copying without asking the backend whether that browser session was still valid. A revoked key could therefore remain visible in Connections. Rejoining with the same display name creates an independent participant session and key; it does not replace an earlier session.

The fix clears rejected project state, ignores callbacks belonging to a replaced browser session, and validates participant identity before showing, copying or downloading a key. The private download contains the verified participant ID, project ID, key and originating host. It uses the current session key, without returning any stored key from SQLite.

The host and participant follow the same hash lookup. Correct member keys authenticate independently. A host-worker flag on a member profile is a separate registration restriction and gets a separate error.

## Diagnostics and revocation

The connector's --check option validates HTTP identity and then opens an authenticated WebSocket to the exact same host and project. It does not register workers, deliver task prompts or invoke an AI provider. It reports the participant ID and role. Error codes distinguish invalid key format, wrong project, invitation key, deployment token, unknown or revoked key, and authentication-envelope incompatibility.

Connections can regenerate the current user's connector key and download the replacement. Hosts can regenerate or revoke a named participant by ID, including repeated display names. Participant identities and history are preserved. Old HTTP keys are immediately rejected, worker commands recheck authorization, and active WebSockets close on the next snapshot check.

Updating code does not rotate keys or alter existing tasks. Existing LAN traffic remains unencrypted. Keep access files private and transfer only the PC participant's file to the PC.

## Laptop commands

Run from the existing AgentMesh source folder. The host uses its existing database and .env.

~~~powershell
.\stop.ps1
.\start.ps1 -BindHost 192.168.1.23 -Port 8000
.\status.ps1
~~~

Open the existing project and select Connections. Use Download participant access file only from the participant session that will run the worker. If the browser says the session is revoked, use Open saved project with a current private access file. The host can regenerate a participant's access by its ID. It is unnecessary to create a new project.

## PC commands

From the PC's Git clone, update the application and its Python dependencies:

~~~powershell
git pull --ff-only
.\setup.ps1 -WorkerOnly
.\.venv\Scripts\python.exe -m connector --version
~~~

Open the LAN dashboard on the PC and sign in as the PC participant. In Connections, download participant-access.json. Then run the following. The two prompts ask for file paths, not credential values. No key is printed.

~~~powershell
$accessFile = Read-Host "Full path to participant-access.json"
$profileFile = Read-Host "Full path to your device.json"
$participant = Get-Content -Raw -LiteralPath $accessFile | ConvertFrom-Json
.\.venv\Scripts\python.exe -m connector --server http://192.168.1.23:8000 --project $participant.project_id --config $profileFile --credentials $accessFile --check
~~~

The expected result is that HTTP and WebSocket checks both pass for the same member ID. On an older host, the check explains that access verification is missing. Update and restart that host.

For the first registered worker, use a manual-mode profile and run the same command without --check. A Codex-mode worker can invoke paid work when the scheduler assigns it a task. Connection testing does not require that. The desktop needs its own device and worker IDs, and its profile must not request a host-worker role while signed in as a member.

## Verification limits

The participant's original rejected key value was not collected, so the precise state of that PC terminal cannot be inferred from the old generic error alone. The stale-key dashboard bug is reproducible. The new diagnostic command validates the actual downloaded file without disclosing it.

Physical PC execution still requires the operator to run the updated connector there. Tests executed on the laptop do not constitute physical multi-device validation.

## Current authentication verification

The repaired version passed 35 backend tests, 4 frontend unit tests, 5 Chrome tests and a production build. A targeted rerun passed all 6 authentication diagnostic tests. Live provider tests were excluded. Host and member credentials independently passed HTTP and WebSocket checks against the LAN host, with separate participant identities.

Integration fixtures registered host and participant manual workers simultaneously using separate credentials. The rendered browser fixture verified that the downloaded participant key matched the member session rather than the host session, then verified that revocation removed access to the old key controls. Other fixtures covered malformed keys, invitations, deployment tokens, wrong project IDs and permission boundaries.

The live LAN checks originated on the laptop. Physical execution of the new PC connector is still required. The existing project, participant records, database and configuration were preserved. This repair does not require rotating the host token or creating another project.
