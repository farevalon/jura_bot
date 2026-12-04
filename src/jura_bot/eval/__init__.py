# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Model evaluation: versioned synthetic datasets, suites, metrics and the audit report.

``jura-bot eval run`` runs the suites against the configured models and writes
``reports/evaluation/latest.md`` (committed, the audit record) and appends one row to
``reports/evaluation/history.csv``; raw per-case output goes to the git-ignored
``reports/evaluation/runs/<timestamp>/``. Every dataset is synthetic (CLAUDE.md
invariant 2); the run uses its own data directory and an in-memory key.
"""
