# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""No original personal data in the vector store, meta.db, audit.db or the logs (ADR-0004).

Every byte the pipeline writes under DATA_DIR is searched for the planted originals,
including the original file name. The vault is excluded: it holds them encrypted.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path

import pytest
from conftest import make_pdf
from faker import Faker

from jura_bot.pipeline import Pipeline

pytestmark = pytest.mark.privacy


def _document(fake: Faker) -> tuple[list[str], list[str]]:
    # first + last name only: Faker titles and suffixes (Dr., B.Sc.) would blur the check
    plaintiff = f"{fake.first_name()} {fake.last_name()}"
    witness = f"{fake.first_name_female()} {fake.last_name()}"
    company = f"{fake.last_name()} Logistik GmbH"
    iban = fake.iban()
    email = fake.email()
    pages = [
        f"Amtsgericht Bonn\nIn dem Rechtsstreit\ndes Herrn {plaintiff},\nKläger,\n"
        f"gegen die {company},\nBeklagte,\nwegen Zahlung nach § 280 Abs. 1 BGB.",
        f"Der Kläger überwies den Betrag von dem Konto {iban}.\n"
        f"Die Zeugin {witness} bestätigte dies per E-Mail an {email}.",
    ]
    surname = plaintiff.split()[-1]
    return pages, [plaintiff, witness, company, iban, email, surname]


def _files_containing(root: Path, needles: list[str]) -> dict[str, list[str]]:
    hits: dict[str, list[str]] = {}
    for path in root.rglob("*"):
        if not path.is_file() or path.name.startswith("vault.db"):
            continue
        raw = path.read_bytes()
        for needle in needles:
            for encoding in ("utf-8", "utf-16-le"):
                if needle.encode(encoding) in raw:
                    hits.setdefault(str(path.relative_to(root)), []).append(needle)
    return hits


@pytest.mark.req("REQ-PRIV-002")
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_no_originals_reach_storage_or_logs(
    make_pipeline: Callable[..., Pipeline],
    caplog: pytest.LogCaptureFixture,
    seed: int,
) -> None:
    fake = Faker("de_DE")
    fake.seed_instance(seed)
    pages, originals = _document(fake)
    file_name = f"Klage_{originals[0].replace(' ', '_')}.pdf"
    pipeline = make_pipeline(f"user{seed}")

    with caplog.at_level(logging.DEBUG):
        result = pipeline.ingest(file_name, make_pdf(pages), doc_type="judgment")
    assert result.status == "indexed"

    stored = " ".join(c.text for c in pipeline.store.stored_chunks())
    for original in originals:
        assert original not in stored, "original in the vector store"
    record = pipeline.documents()[0]
    for original in originals:
        assert original not in record.title
    assert "§ 280 Abs. 1 BGB" in stored and "Amtsgericht Bonn" in stored  # legal text kept

    data_dir = pipeline.settings.data_dir
    assert _files_containing(Path(data_dir), [*originals, file_name]) == {}
    log_text = caplog.text + " ".join(str(r.__dict__) for r in caplog.records)
    for original in [*originals, file_name]:
        assert original not in log_text
