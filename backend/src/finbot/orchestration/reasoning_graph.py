"""The question and calculation graphs: UC-10 and UC-11 (brief section 2).

Question (UC-10):        prepare -> route -> translate -> retrieve -> draft -> verify
                               -> record
Calculation (UC-11):     start -> retrieve -> select_rule -> execute -> cross_check
                               -> explain -> verify -> record

Every node after the first may settle what the user receives (out of scope,
declined, model unavailable); a conditional edge then sends the state
straight to ``record``. The graphs sequence and route; the rules, the
drafter and verification decide.
"""

from __future__ import annotations

from collections.abc import Callable
from itertools import pairwise
from typing import Any

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from finbot.orchestration.nodes.reasoning.calculation import (
    CrossCheck,
    ExecuteRule,
    ExplainResult,
    RecordCalculation,
    RetrieveForCalculation,
    SelectRule,
    StartCalculation,
    VerifyExplanation,
)
from finbot.orchestration.nodes.reasoning.dependencies import ReasoningDependencies
from finbot.orchestration.nodes.reasoning.question import (
    DraftAnswer,
    PrepareQuestion,
    RecordAnswer,
    RetrieveForQuestion,
    RouteQuestion,
    TranslateQuestion,
    VerifyAnswer,
)
from finbot.orchestration.reasoning_state import CalculationState, QuestionState

QuestionGraph = CompiledStateGraph[QuestionState, Any, QuestionState, QuestionState]
CalculationGraph = CompiledStateGraph[CalculationState, Any, CalculationState, CalculationState]
RECORD = "record"


def _settled_or(next_node: str) -> Callable[[QuestionState | CalculationState], str]:
    """Route to ``record`` once a node has settled the result, else onward."""

    def choose(state: QuestionState | CalculationState) -> str:
        return RECORD if "result" in state else next_node

    return choose


def _chain(graph: StateGraph[Any, Any, Any, Any], nodes: list[str]) -> None:
    """Each node leads to the next unless it settled the result."""
    for current, following in pairwise(nodes):
        graph.add_conditional_edges(current, _settled_or(following), [following, RECORD])
    graph.add_edge(nodes[-1], RECORD)
    graph.add_edge(RECORD, END)


def build_question_graph(dependencies: ReasoningDependencies) -> QuestionGraph:
    """Wire the UC-10 nodes; the result is reusable across questions."""
    graph = StateGraph(QuestionState)
    graph.add_node("prepare", PrepareQuestion(dependencies))
    graph.add_node("route", RouteQuestion())
    graph.add_node("translate", TranslateQuestion(dependencies.translator))
    graph.add_node("retrieve", RetrieveForQuestion(dependencies))
    graph.add_node("draft", DraftAnswer(dependencies))
    graph.add_node("verify", VerifyAnswer(dependencies))
    graph.add_node(RECORD, RecordAnswer(dependencies))
    graph.add_edge(START, "prepare")
    graph.add_edge("prepare", "route")
    graph.add_edge("route", "translate")
    _chain(graph, ["translate", "retrieve", "draft", "verify"])
    return graph.compile(name="tax_question")


def build_calculation_graph(dependencies: ReasoningDependencies) -> CalculationGraph:
    """Wire the UC-11 nodes; the result is reusable across calculations."""
    graph = StateGraph(CalculationState)
    graph.add_node("start", StartCalculation(dependencies))
    graph.add_node("retrieve", RetrieveForCalculation(dependencies))
    graph.add_node("select_rule", SelectRule(dependencies))
    graph.add_node("execute", ExecuteRule())
    graph.add_node("cross_check", CrossCheck())
    graph.add_node("explain", ExplainResult(dependencies))
    graph.add_node("verify", VerifyExplanation(dependencies))
    graph.add_node(RECORD, RecordCalculation(dependencies))
    graph.add_edge(START, "start")
    _chain(
        graph,
        ["start", "retrieve", "select_rule", "execute", "cross_check", "explain", "verify"],
    )
    return graph.compile(name="tax_calculation")
