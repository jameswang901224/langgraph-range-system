"""Check whether the queried knowledge is complete enough for blueprint generation."""

from typing import Any

from langgraph.types import Command

from src.graph.state import RangeBuildState
from src.graph.conditions import _is_knowledge_complete


class KnowledgeCheckNode:
    """Node: evaluate knowledge completeness across three dimensions:
    - Attack tactical phases
    - Weapon/tool information
    - Target information
    """

    def __call__(self, state: RangeBuildState) -> Command[Any]:
        if not state.knowledge_data:
            return Command(
                update={},
                goto="notify_incomplete",
            )

        complete = _is_knowledge_complete(state.knowledge_data)

        if complete:
            return Command(
                update={},
                goto="blueprint_gen",
            )

        if state.query_retry_count >= state.max_query_retries:
            return Command(
                update={},
                goto="notify_incomplete",
            )

        return Command(
            update={},
            goto="knowledge_query",
        )
