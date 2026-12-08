# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Network policy: local mode never leaves the machine (REQ-PRIV-007, ADR-0024).

In local mode jura_bot talks only to the loopback interface, which in practice means
Ollama on ``127.0.0.1``. This module holds the checks the rest of the code relies on:

* :func:`is_loopback_url`: the Ollama URL must point at this machine in local mode
  (checked by :class:`jura_bot.config.Settings`);
* :func:`is_remote_ollama_model`: Ollama's "cloud" models (``…-cloud``) are served
  through the local Ollama API but run on ollama.com, so they are refused in local mode;
* :func:`offline_suffix_list`: Presidio's e-mail recognizer uses ``tldextract``, which
  downloads the public suffix list from the internet on first use; jura_bot replaces
  its extractor with one that uses only the list bundled with the package.

Model downloads (``ollama pull``, ``jura-bot doctor --install-models``) are explicit
set-up steps run by the user, never something the app does on its own.
"""

from __future__ import annotations

import ipaddress
from urllib.parse import urlsplit

LOCALHOST_NAMES = frozenset({"localhost"})
_REMOTE_MODEL_SUFFIXES = ("-cloud", ":cloud")


class NetworkPolicyError(ValueError):
    """A setting or model would make local mode reach beyond this machine."""


def is_loopback_host(host: str | None) -> bool:
    if not host:
        return False
    host = host.strip("[]").lower()
    if host in LOCALHOST_NAMES:
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def is_loopback_url(url: str) -> bool:
    """True if ``url`` points at this machine (127.0.0.0/8, ::1 or ``localhost``)."""
    return is_loopback_host(urlsplit(url).hostname)


def is_remote_ollama_model(name: str) -> bool:
    """Ollama cloud models (``gpt-oss:120b-cloud``) run on ollama.com, not locally."""
    return name.lower().endswith(_REMOTE_MODEL_SUFFIXES)


def check_local_model(name: str) -> str:
    if is_remote_ollama_model(name):
        raise NetworkPolicyError(
            f"{name!r} is an Ollama cloud model; local mode uses only models that run "
            "on this machine"
        )
    return name


_OFFLINE_APPLIED = False


def offline_suffix_list() -> None:
    """Make ``tldextract`` use its bundled public suffix list, never the internet.

    ``tldextract.extract`` (called by Presidio's ``EmailRecognizer``) reads the module
    global ``TLD_EXTRACTOR`` at call time; it is replaced once with an extractor that has
    no download URLs and no disk cache (the default cache lives in the home directory).
    """
    global _OFFLINE_APPLIED
    if _OFFLINE_APPLIED:
        return
    from tldextract import tldextract as module

    module.TLD_EXTRACTOR = module.TLDExtract(
        suffix_list_urls=(), cache_dir=None, fallback_to_snapshot=True
    )
    _OFFLINE_APPLIED = True
