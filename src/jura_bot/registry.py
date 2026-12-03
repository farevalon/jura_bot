# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Plugin discovery through entry points (ADR-0012).

The built-in ``de_law`` pack is always loaded, even from a source tree whose entry
points are not installed, so a broken install can never mean *fewer* recognizers.
"""

from __future__ import annotations

from importlib.metadata import entry_points

from jura_bot.interfaces import RecognizerPack

RECOGNIZER_GROUP = "jura_bot.recognizers"


class PluginError(RuntimeError):
    """A plugin could not be loaded or does not implement its protocol."""


def recognizer_packs() -> list[RecognizerPack]:
    from jura_bot.plugins.de_law import pack as de_law

    packs: dict[str, RecognizerPack] = {de_law.name: de_law}
    for ep in entry_points(group=RECOGNIZER_GROUP):
        try:
            obj = ep.load()
        except Exception as exc:  # a broken plugin must not be skipped silently
            raise PluginError(f"recognizer pack {ep.name!r} failed to load") from exc
        candidate = obj() if callable(obj) and not isinstance(obj, RecognizerPack) else obj
        if not isinstance(candidate, RecognizerPack):
            raise PluginError(f"entry point {ep.name!r} is not a RecognizerPack")
        packs.setdefault(candidate.name, candidate)
    return [packs[name] for name in sorted(packs)]
