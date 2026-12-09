from __future__ import annotations

from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from finbot.application.transaction_import_service import ImportPreview
from finbot.domain.enums import (
    DateFormat,
    ImportFileFormat,
    ImportStatus,
    MappingSource,
    RecordField,
)
from finbot.domain.models.transaction import (
    MAX_HEADER_LENGTH,
    ColumnMapping,
    RejectedRow,
    TransactionImport,
)

Header = Annotated[str, StringConstraints(min_length=1, max_length=MAX_HEADER_LENGTH)]


class MappingBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    columns: dict[RecordField, Header] = Field(max_length=len(RecordField))
    date_format: DateFormat

    def to_mapping(self) -> ColumnMapping:
        return ColumnMapping(dict(self.columns), self.date_format)

    @classmethod
    def of(cls, mapping: ColumnMapping) -> MappingBody:
        return cls(columns=dict(mapping.columns), date_format=mapping.date_format)


class RejectedRowResponse(BaseModel):
    row_number: int
    reason: str
    field: RecordField | None

    @classmethod
    def of(cls, row: RejectedRow) -> RejectedRowResponse:
        return cls(row_number=row.row_number, reason=row.reason, field=row.field)


class ImportResponse(BaseModel):
    import_id: UUID
    source_filename: str
    file_format: ImportFileFormat
    status: ImportStatus
    headers: list[str]
    total_rows: int
    processed_rows: int
    accepted_count: int
    rejected_count: int
    batch_count: int
    mapping: MappingBody | None
    mapping_source: MappingSource | None
    rejected_rows: list[RejectedRowResponse]
    has_rejected_rows_file: bool
    uploaded_at: datetime
    completed_at: datetime | None
    failure_reason: str | None

    @classmethod
    def of(cls, found: TransactionImport) -> ImportResponse:
        return cls(
            import_id=found.import_id,
            source_filename=found.source_filename,
            file_format=found.file_format,
            status=found.status,
            headers=list(found.headers),
            total_rows=found.total_rows,
            processed_rows=found.processed_rows,
            accepted_count=found.accepted_count,
            rejected_count=found.rejected_count,
            batch_count=found.batch_count,
            mapping=MappingBody.of(found.mapping) if found.mapping is not None else None,
            mapping_source=found.mapping_source,
            rejected_rows=[RejectedRowResponse.of(row) for row in found.rejected_rows],
            has_rejected_rows_file=found.rejected_values is not None,
            uploaded_at=found.uploaded_at,
            completed_at=found.completed_at,
            failure_reason=found.failure_reason,
        )


class ImportPreviewResponse(BaseModel):
    transaction_import: ImportResponse
    rows: list[list[str]]
    proposal: MappingBody
    proposal_source: MappingSource
    required_fields: list[RecordField]

    @classmethod
    def of(cls, preview: ImportPreview) -> ImportPreviewResponse:
        return cls(
            transaction_import=ImportResponse.of(preview.transaction_import),
            rows=[list(row) for row in preview.rows],
            proposal=MappingBody.of(preview.proposal),
            proposal_source=preview.proposal_source,
            required_fields=[RecordField.DATE, RecordField.DESCRIPTION, RecordField.AMOUNT],
        )
