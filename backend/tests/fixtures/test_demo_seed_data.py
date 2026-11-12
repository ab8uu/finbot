"""The demo seed's ground truth names only fields the documents really have."""

from __future__ import annotations

from scripts.seed_demo import DOCUMENTS, TAX_YEAR, ground_truth

from finbot.domain.document_kinds import kind_of


def test_every_corrected_value_is_a_field_of_its_kind() -> None:
    truth = ground_truth()

    for document_type, path in DOCUMENTS:
        assert path.is_file()
        names = {spec.name for spec in kind_of(document_type).field_specs(TAX_YEAR)}
        assert set(truth[document_type]) <= names, document_type
