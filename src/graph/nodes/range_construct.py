"""Send construction commands to the range system via MCP."""

from typing import Any

from langgraph.types import Command

from src.graph.state import RangeBuildState
from src.mcp.range_mcp import RangeMcpClient


class RangeConstructNode:
    """Node: convert blueprint to instructions and send to range system via MCP."""

    def __call__(self, state: RangeBuildState) -> Command[Any]:
        if not state.blueprint:
            return Command(
                update={
                    "construction_result": {"success": False, "error": "蓝图为空"},
                    "final_message": "错误：蓝图为空，无法执行构建。",
                },
                goto="__end__",
            )

        client = RangeMcpClient()
        result = client.deploy(state.blueprint)

        return Command(
            update={"construction_result": result},
            goto="error_recovery" if not result.get("success") else "notify_success",
        )
