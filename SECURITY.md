# Security Policy

## Supported versions
Only the latest release on `main` receives fixes (the project is alpha).

## Reporting a vulnerability
Please **do not open a public issue**. Use GitHub's **"Report a vulnerability"** (Security tab →
Advisories). Include steps to reproduce and impact. Expect a first reply within 14 days.

## Security model
* The backend binds to `127.0.0.1` by default. `--lan` / `-Lan` exposes it to the local network;
  use only on a trusted network and never port-forward it.
* Every REST and WebSocket call needs a random access token (`userdata/access_token.txt`).
  `/api/bootstrap` hands the token only to loopback clients that address the server as
  `127.0.0.1`/`localhost` (DNS-rebinding defence). Tokens are compared in constant time and
  redacted from access logs.
* LAN traffic is plain HTTP/WS (token-protected, **not encrypted**).
* Imported texts are parsed as data only; file names are sanitised. Request sizes are limited.
* No telemetry and no outbound connections except the optional model download from Hugging Face.
