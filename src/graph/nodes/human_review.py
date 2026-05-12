"""Human-in-the-loop review node for blueprint approval."""

from typing import Any

from langgraph.types import Command, interrupt

from src.graph.state import RangeBuildState


class HumanReviewNode:
    """Node: present blueprint to user, wait for review via interrupt.

    Uses LangGraph's interrupt mechanism to pause execution and wait
    for human input. The user can:
    - Approve: blueprint_approved = True → proceed to compliance check
    - Request modifications: blueprint_modifications → regenerate blueprint
    - Cancel: set final_message → terminate
    """

    def __call__(self, state: RangeBuildState) -> Command[Any]:
        if not state.blueprint:
            return Command(
                update={"final_message": "错误：蓝图为空，无法进行审核。"},
                goto="__end__",
            )

        blueprint = state.blueprint

        # Present blueprint to user via interrupt
        review_result = interrupt({
            "type": "blueprint_review",
            "title": "靶场蓝图审核",
            "content": {
                "name": blueprint.name,
                "attack_actor": blueprint.attack_actor,
                "target_industry": blueprint.target_industry,
                "network_segments": [s.model_dump() for s in blueprint.network_segments],
                "nodes": [n.model_dump() for n in blueprint.nodes],
                "attack_steps": [s.model_dump() for s in blueprint.attack_steps],
                "success_criteria": blueprint.success_criteria,
                "estimated_duration": blueprint.estimated_duration,
                "notes": blueprint.notes,
            },
            "actions": [
                {"type": "approve", "label": "审核通过"},
                {"type": "modify", "label": "修改建议", "input_required": True},
                {"type": "cancel", "label": "取消构建"},
            ],
        })

        action = review_result.get("type", "cancel")

        if action == "approve":
            return Command(
                update={"blueprint_approved": True, "blueprint_modifications": None},
                goto="compliance_check",
            )
        elif action == "modify":
            modifications = review_result.get("modifications", "")
            if not modifications:
                modifications = "用户未提供具体修改意见，请重新优化蓝图"
            return Command(
                update={
                    "blueprint_approved": False,
                    "blueprint_modifications": modifications,
                },
                goto="blueprint_gen",
            )
        else:
            return Command(
                update={"final_message": "用户已取消靶场构建。"},
                goto="__end__",
            )
