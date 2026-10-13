"""Node: local OCR and layout (UC-04 step 4). A failure propagates so the job retries."""

from __future__ import annotations

from finbot.orchestration.nodes.ingestion.dependencies import IngestionDependencies
from finbot.orchestration.state import IngestionState


class RecognizeText:
    """Runs the injected OCR engine, which works in-process."""

    def __init__(self, dependencies: IngestionDependencies) -> None:
        """Dependencies are shared by every run."""
        self._deps = dependencies

    async def __call__(self, state: IngestionState) -> IngestionState:
        """The recognised lines of every page."""
        return {"ocr": await self._deps.ocr_engine.recognize(state["file"], state["mime_type"])}
