# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Mandatory pseudonymization (ADR-0003, ADR-0004) and the per-user vault (ADR-0009)."""

from jura_bot.privacy.types import PrivacyViolationError, PseudonymizedText

__all__ = ["PrivacyViolationError", "PseudonymizedText"]
