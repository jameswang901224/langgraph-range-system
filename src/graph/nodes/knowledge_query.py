"""Query knowledge graph via MCP for attack-related knowledge."""

from typing import Any

from langgraph.types import Command

from src.graph.state import RangeBuildState
from src.mcp.knowledge_mcp import KnowledgeMcpClient


class KnowledgeQueryNode:
    """Node: query knowledge graph via MCP for tactical phases, weapons, targeting info."""

    def __call__(self, state: RangeBuildState) -> Command[Any]:
        if not state.query_params:
            state.final_message = "错误：缺少查询参数，无法执行知识查询。"
            return Command(
                update={"final_message": state.final_message},
                goto="__end__",
            )

        client = KnowledgeMcpClient()
        knowledge = client.query(state.query_params)

        new_count = state.query_retry_count + 1

        return Command(
            update={
                "knowledge_data": knowledge,
                "query_retry_count": new_count,
            },
            goto="knowledge_check",
        )
