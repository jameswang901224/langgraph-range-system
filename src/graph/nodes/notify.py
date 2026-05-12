"""Result notification nodes for different terminal states."""

from typing import Any

from langgraph.types import Command

from src.graph.state import RangeBuildState


def _build_blueprint_summary(state: RangeBuildState) -> str:
    """Build a readable summary of the blueprint for the user."""
    if not state.blueprint:
        return ""
    bp = state.blueprint
    lines = [
        f"靶场名称: {bp.name}",
        f"攻击方: {bp.attack_actor}",
        f"目标行业: {bp.target_industry}",
        f"预估时长: {bp.estimated_duration}",
        "---",
        "网络分段:",
    ]
    for seg in bp.network_segments:
        lines.append(f"  - {seg.name} ({seg.cidr}): {seg.purpose}")
    lines.append("节点列表:")
    for node in bp.nodes:
        lines.append(f"  - {node.name} ({node.role}): {node.ip_address}")
    lines.append("攻击步骤:")
    for step in bp.attack_steps:
        tool_str = f" [{step.tool}]" if step.tool else ""
        lines.append(f"  - [{step.phase}] {step.action} → {step.target}{tool_str}")
    lines.append("成功标准:")
    for c in bp.success_criteria:
        lines.append(f"  - {c}")
    return "\n".join(lines)


class NotifyNode:
    """Collection of notification node functions for terminal states."""

    @staticmethod
    def node_notify_incomplete(state: RangeBuildState) -> Command[Any]:
        """Notify user that knowledge is insufficient to build a range."""
        msg = (
            f"知识信息不足，无法构建完整的靶场方案。\n"
            f"已尝试查询 {state.query_retry_count} 次，"
            f"但仍缺少关键的战术阶段、武器工具或目标信息。\n"
        )
        if state.query_params:
            msg += (
                f"\n当前查询信息:\n"
                f"  攻击方: {state.query_params.attack_actor}\n"
                f"  目标行业: {state.query_params.target_industry}\n"
                f"  攻击类型: {state.query_params.attack_type}\n"
            )
        msg += "\n请补充更多信息后重新尝试。"

        return Command(
            update={"final_message": msg},
            goto="__end__",
        )

    @staticmethod
    def notify_success(state: RangeBuildState) -> Command[Any]:
        """Notify user that range construction succeeded."""
        bp_summary = _build_blueprint_summary(state)

        result = state.construction_result or {}
        deploy_info = result.get("detail", "")

        msg = (
            "靶场构建成功！\n\n"
            f"{bp_summary}\n"
        )
        if deploy_info:
            msg += f"\n部署信息:\n{deploy_info}\n"
        msg += "\n您可以登录靶场系统查看和管理该靶场环境。"

        return Command(
            update={"final_message": msg},
            goto="__end__",
        )

    @staticmethod
    def notify_failure(state: RangeBuildState) -> Command[Any]:
        """Notify user that range construction failed after retries."""
        msg = (
            "靶场构建失败。\n\n"
            f"错误信息: {state.error_info or '未知错误'}\n"
            f"已尝试构建 {state.construct_retry_count} 次。\n"
        )
        if state.blueprint:
            bp_summary = _build_blueprint_summary(state)
            msg += f"\n当前蓝图信息:\n{bp_summary}\n"
        msg += "\n请检查日志并根据错误信息调整后重试。"

        return Command(
            update={"final_message": msg},
            goto="__end__",
        )
