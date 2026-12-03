# 0010 – Caddy as the reverse proxy for TLS

## Status

Accepted

## Date

2026-12-02

## Context

The cloud deployment runs Streamlit on a VM with a public IP. It needs HTTPS with automatic certificates, security headers and rate limiting, and institutions should not have to put much effort into configuring it.

## Decision

**Caddy** runs in front of the Streamlit container in Docker Compose. It terminates TLS with automatic certificates (kept in the `caddy_data` volume, mode 700), sets the security headers and rate-limits the login path. Only Caddy is exposed; the app and Ollama stay on the internal network.

## Consequences

- Certificates are managed automatically, and the Caddyfile stays short.
- Tests check the headers and the TLS config (curl, testssl.sh), and a ZAP baseline scan runs against staging.
- Rate limiting may need an extra Caddy module (Open – see ROADMAP).

## Alternatives considered

- nginx with certbot – more moving parts.
- Traefik – more complex to configure for a single service.

## Links

- [Initial design](../../design/0001-initial-design.md)
