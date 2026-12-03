# 0008 – App-managed authentication with argon2id

## Status

Accepted

## Date

2026-12-02

## Context

Cloud mode has several users on one VM, and not every institution has an identity provider. Local mode has a single user on a laptop.

## Decision

Accounts are managed in the app, in cloud mode only. It has the roles `admin` and `user`, a password policy, lockout, idle timeout, logout and signed sessions. Passwords are hashed with **argon2id** (`argon2-cffi`, OWASP parameters). The admin bootstrap password is a one-time value that must be changed at first login. Local mode has no login. Auth sits behind the `AuthBackend` Protocol.

## Consequences

- No dependency on an external identity provider, and setup stays simple.
- The project owns security-sensitive code, which the security tests and the pentest cover.
- SSO/OIDC is Open – see ROADMAP; the `AuthBackend` Protocol leaves room for it.

## Alternatives considered

- bcrypt – older; argon2id is the current OWASP recommendation. It appeared in an early draft of the design and was superseded.
- An external IdP (OIDC) only – not every institution has one.
- Basic auth at the reverse proxy – no roles and no per-user isolation inside the app.

## Links

- [Initial design](../../design/0001-initial-design.md)
