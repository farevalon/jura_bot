# 0011 – License under EUPL-1.2 and use the DCO

## Status

Accepted

## Date

2026-12-02

## Context

jura_bot is aimed at public bodies and institutions in the EU, which should be able to reuse it and contribute back. Contributions, including AI-assisted ones, need a clear record of where they came from.

## Decision

- The project is licensed under **EUPL-1.2**.
- Every file carries SPDX information, and REUSE compliance is checked in CI (`reuse lint`).
- Contributors sign off their commits with the **Developer Certificate of Origin** (`git commit -s`), which CI checks.
- AI-assisted contributions are allowed if they are disclosed and reviewed by a human.
- AGPL dependencies such as PyMuPDF are avoided; pypdfium2 is used instead.

## Consequences

- An EU copyleft license, legally valid in all EU languages and with a compatibility list.
- A lightweight contribution process, with no CLA.
- Third-party and model licenses must be tracked in `docs/licensing.md`.

## Alternatives considered

- MIT or Apache-2.0 – permissive, so public-sector improvements need not flow back.
- AGPL – more restrictive and less familiar to public bodies.
- A CLA – more burden on contributors.

## Links

- [Initial design](../../design/0001-initial-design.md)
