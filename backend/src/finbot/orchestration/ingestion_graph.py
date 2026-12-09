from __future__ import annotations

from collections.abc import Callable
from typing import Any, Literal

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from finbot.domain.enums import DocumentStatus
from finbot.orchestration.nodes.ingestion.check_quality import CheckQuality
from finbot.orchestration.nodes.ingestion.classify_document import ClassifyDocument
from finbot.orchestration.nodes.ingestion.dependencies import IngestionDependencies
from finbot.orchestration.nodes.ingestion.extract_fields import ExtractFields
from finbot.orchestration.nodes.ingestion.load_document import LoadDocument
from finbot.orchestration.nodes.ingestion.mask_pii import MaskPii
from finbot.orchestration.nodes.ingestion.recognize_text import RecognizeText
from finbot.orchestration.nodes.ingestion.record_outcome import RecordOutcome, RejectDocument
from finbot.orchestration.state import IngestionState

IngestionGraph = CompiledStateGraph[IngestionState, Any, IngestionState, IngestionState]


def accepted_or_rejected(state: IngestionState) -> Literal["accepted", "rejected"]:
    return "rejected" if "rejection" in state else "accepted"


ConfidenceRoute = Literal["extracted", "needs_review"]


def route_on_confidence(threshold: float) -> Callable[[IngestionState], ConfidenceRoute]:

    def route(state: IngestionState) -> ConfidenceRoute:
        flagged = any(field.is_flagged(threshold) for field in state["fields"])
        return "needs_review" if flagged else "extracted"

    return route


def build_ingestion_graph(dependencies: IngestionDependencies) -> IngestionGraph:
    graph = StateGraph(IngestionState)
    graph.add_node("load_document", LoadDocument(dependencies))
    graph.add_node("check_quality", CheckQuality())
    graph.add_node("recognize_text", RecognizeText(dependencies))
    graph.add_node("mask_pii", MaskPii(dependencies))
    graph.add_node("classify_document", ClassifyDocument())
    graph.add_node("extract_fields", ExtractFields(dependencies))
    graph.add_node("mark_extracted", RecordOutcome(dependencies, DocumentStatus.EXTRACTED))
    graph.add_node("mark_needs_review", RecordOutcome(dependencies, DocumentStatus.NEEDS_REVIEW))
    graph.add_node("reject_document", RejectDocument(dependencies))

    graph.add_edge(START, "load_document")
    graph.add_edge("load_document", "check_quality")
    graph.add_conditional_edges(
        "check_quality",
        accepted_or_rejected,
        {"accepted": "recognize_text", "rejected": "reject_document"},
    )
    graph.add_edge("recognize_text", "mask_pii")
    graph.add_edge("mask_pii", "classify_document")
    graph.add_conditional_edges(
        "classify_document",
        accepted_or_rejected,
        {"accepted": "extract_fields", "rejected": "reject_document"},
    )
    graph.add_conditional_edges(
        "extract_fields",
        route_on_confidence(dependencies.confidence_threshold),
        {"extracted": "mark_extracted", "needs_review": "mark_needs_review"},
    )
    for terminal in ("mark_extracted", "mark_needs_review", "reject_document"):
        graph.add_edge(terminal, END)
    return graph.compile(name="document_ingestion")
