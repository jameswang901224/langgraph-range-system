import os

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import StateGraph, START, END

from src.graph.state import RangeBuildState
from src.graph.conditions import (
    route_after_knowledge_check,
    route_after_human_review,
    route_after_compliance,
    route_after_construction,
)

# Lazy imports for nodes to avoid circular deps
from src.graph.nodes.input_parser import InputParserNode
from src.graph.nodes.knowledge_query import KnowledgeQueryNode
from src.graph.nodes.knowledge_check import KnowledgeCheckNode
from src.graph.nodes.blueprint_gen import BlueprintGenNode
from src.graph.nodes.human_review import HumanReviewNode
from src.graph.nodes.compliance_check import ComplianceCheckNode
from src.graph.nodes.range_construct import RangeConstructNode
from src.graph.nodes.error_recovery import ErrorRecoveryNode
from src.graph.nodes.notify import NotifyNode


def build_range_graph() -> StateGraph:
    """Build and return the compiled LangGraph StateGraph for range construction."""
    builder = StateGraph(RangeBuildState)

    # --- Register nodes ---
    builder.add_node("input_parser", InputParserNode())
    builder.add_node("knowledge_query", KnowledgeQueryNode())
    builder.add_node("knowledge_check", KnowledgeCheckNode())
    builder.add_node("blueprint_gen", BlueprintGenNode())
    builder.add_node("human_review", HumanReviewNode())
    builder.add_node("compliance_check", ComplianceCheckNode())
    builder.add_node("range_construct", RangeConstructNode())
    builder.add_node("error_recovery", ErrorRecoveryNode())
    builder.add_node("notify_incomplete", NotifyNode.node_notify_incomplete)
    builder.add_node("notify_success", NotifyNode.notify_success)
    builder.add_node("notify_failure", NotifyNode.notify_failure)

    # --- Edges ---

    # START -> input_parser
    builder.add_edge(START, "input_parser")

    # input_parser -> knowledge_query
    builder.add_edge("input_parser", "knowledge_query")

    # knowledge_query -> knowledge_check
    builder.add_edge("knowledge_query", "knowledge_check")

    # knowledge_check -> conditional routing
    builder.add_conditional_edges(
        "knowledge_check",
        route_after_knowledge_check,
        {
            "blueprint_gen": "blueprint_gen",
            "knowledge_query": "knowledge_query",
            "notify_incomplete": "notify_incomplete",
        },
    )

    # blueprint_gen -> human_review
    builder.add_edge("blueprint_gen", "human_review")

    # human_review -> conditional routing
    builder.add_conditional_edges(
        "human_review",
        route_after_human_review,
        {
            "compliance_check": "compliance_check",
            "blueprint_gen": "blueprint_gen",
        },
    )

    # compliance_check -> conditional routing
    builder.add_conditional_edges(
        "compliance_check",
        route_after_compliance,
        {
            "range_construct": "range_construct",
            "human_review": "human_review",
        },
    )

    # range_construct -> conditional routing
    builder.add_conditional_edges(
        "range_construct",
        route_after_construction,
        {
            "notify_success": "notify_success",
            "error_recovery": "error_recovery",
            "notify_failure": "notify_failure",
        },
    )

    # error_recovery -> range_construct (retry loop)
    builder.add_edge("error_recovery", "range_construct")

    # Notify endpoints -> END
    builder.add_edge("notify_incomplete", END)
    builder.add_edge("notify_success", END)
    builder.add_edge("notify_failure", END)

    checkpointer = MemorySaver()
    return builder.compile(checkpointer=checkpointer)


range_graph = build_range_graph()
