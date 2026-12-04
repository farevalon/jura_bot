# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Chunking, embeddings, the per-user vector store and the BM25 index.

Everything here receives :class:`~jura_bot.privacy.types.PseudonymizedText` only
(ADR-0004): no original personal data is embedded or stored in the vector store.
"""
