from __future__ import annotations

import csv
import io
from collections.abc import Mapping
from decimal import Decimal
from uuid import UUID

from finbot.application.document_query_service import DocumentQueryService
from finbot.application.transaction_import_service import (
    ImportPreview,
    ImportUpload,
    TransactionImportService,
)
from finbot.domain.document_kinds import STATEMENT_TRANSACTIONS
from finbot.domain.enums import DocumentStatus, DocumentType
from finbot.domain.exceptions import FieldValidationError, InvalidDocumentStateError

STATEMENT_HEADERS = ("Date", "Description", "Amount", "Balance")


class StatementImportService:
    def __init__(self, *, queries: DocumentQueryService, imports: TransactionImportService) -> None:
        self._queries = queries
        self._imports = imports

    async def import_statement(self, user_id: UUID, document_id: UUID) -> ImportPreview:
        detail = await self._queries.get_detail(user_id, document_id)
        document = detail.document
        if document.document_type is not DocumentType.BANK_STATEMENT:
            raise FieldValidationError("document_id", ["not_a_bank_statement"])
        if document.status is not DocumentStatus.EXTRACTED:
            raise InvalidDocumentStateError("confirm the statement's fields first")
        values = {
            view.name: shown.text
            for view in detail.fields
            if (shown := view.corrected or view.original) is not None and shown.text is not None
        }
        name = f"statement-{document.tax_year}-{str(document_id)[:8]}.csv"
        return await self._imports.upload(ImportUpload(user_id, name, statement_csv(values)))


def statement_csv(values: Mapping[str, str]) -> bytes:
    table = STATEMENT_TRANSACTIONS
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(STATEMENT_HEADERS)
    for row in range(1, table.max_rows + 1):
        cell = {column: values.get(table.row_field(row, column)) for column in table.columns}
        debit, credit = Decimal(cell["debit"] or 0), Decimal(cell["credit"] or 0)
        if debit == credit == 0:
            continue
        writer.writerow(
            (
                cell["date"] or "",
                cell["description"] or "",
                f"{credit - debit:.2f}",
                cell["balance"] or "",
            )
        )
    return out.getvalue().encode("utf-8")
