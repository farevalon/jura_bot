# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""jura_bot: privacy-first legal RAG assistant.

The public API is exactly what this module exports (see ``__all__``); everything
else is internal and may change without notice. Semantic Versioning applies to
the public API only.
"""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("jura-bot")
except PackageNotFoundError:  # pragma: no cover - running from a source tree
    __version__ = "0.0.0+unknown"

__all__ = ["__version__"]
