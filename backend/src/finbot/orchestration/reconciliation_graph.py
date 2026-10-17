"""The reconciliation graph: UC-08 steps 4-10 (brief section 2).

                       +-> exact_match ----+
    load_inputs -------+-> fuzzy_match ----+--> reconcile -> record_results
                       +-> semantic_match -+

The three matchers are parallel branches, and ``reconcile`` is their join:
LangGraph runs it once, after all three have written their results. The
graph sequences and joins; it scores nothing and classifies nothing itself.
Failures propagate, and the runner decides whether to retry.
"""

from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from finbot.orchestration.nodes.reconciliation.dependencies import ReconciliationDependencies
from finbot.orchestration.nodes.reconciliation.load_inputs import LoadInputs
from finbot.orchestration.nodes.reconciliation.match import ExactMatch, FuzzyMatch, SemanticMatch
from finbot.orchestration.nodes.reconciliation.record_results import Reconcile, RecordResults
from finbot.orchestration.reconciliation_state import ReconciliationState

ReconciliationGraph = CompiledStateGraph[
    ReconciliationState, Any, ReconciliationState, ReconciliationState
]
MATCHERS = ("exact_match", "fuzzy_match", "semantic_match")


def build_reconciliation_graph(dependencies: ReconciliationDependencies) -> ReconciliationGraph:
    """Wire the nodes; the result is reusable across runs."""
    graph = StateGraph(ReconciliationState)
    graph.add_node("load_inputs", LoadInputs(dependencies))
    graph.add_node("exact_match", ExactMatch())
    graph.add_node("fuzzy_match", FuzzyMatch())
    graph.add_node("semantic_match", SemanticMatch(dependencies))
    graph.add_node("reconcile", Reconcile())
    graph.add_node("record_results", RecordResults(dependencies))

    graph.add_edge(START, "load_inputs")
    for matcher in MATCHERS:
        graph.add_edge("load_inputs", matcher)
    graph.add_edge(list(MATCHERS), "reconcile")
    graph.add_edge("reconcile", "record_results")
    graph.add_edge("record_results", END)
    return graph.compile(name="reconciliation")
