from __future__ import annotations

from finbot.orchestration.nodes.ingestion.dependencies import IngestionDependencies
from finbot.orchestration.state import IngestionState


class RecognizeText:
    def __init__(self, dependencies: IngestionDependencies) -> None:
        self._deps = dependencies

    async def __call__(self, state: IngestionState) -> IngestionState:
        return {"ocr": await self._deps.ocr_engine.recognize(state["file"], state["mime_type"])}
