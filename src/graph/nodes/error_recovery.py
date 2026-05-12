"""Error recovery: capture construction failure, attempt automated fix."""

from typing import Any, Optional

from langgraph.types import Command

from src.graph.state import RangeBuildState


class ErrorRecoveryNode:
    """Node: handle construction failure with automatic error recovery.

    Attempts to diagnose the error and prepare a fix before retry.
    If retry count exceeds threshold, halts and notifies the user.
    """

    def __call__(self, state: RangeBuildState) -> Command[Any]:
        if not state.construction_result:
            return Command(
                update={
                    "error_info": "未知错误：未收到构建结果",
                    "final_message": "错误：未收到构建结果。",
                },
                goto="__end__",
            )

        error = state.construction_result.get("error", "未知错误")
        error_detail = state.construction_result.get("detail", "")

        new_count = state.construct_retry_count + 1

        if new_count >= state.max_construct_retries:
            return Command(
                update={
                    "construct_retry_count": new_count,
                    "error_info": f"构建失败，已重试{new_count}次: {error}",
                    "final_message": (
                        f"构建失败，已尝试修复{new_count}次但仍未成功。\n"
                        f"最后一次错误: {error}\n"
                        f"详情: {error_detail}\n"
                        "系统已自动熔断，请检查靶场系统状态后重试。"
                    ),
                },
                goto="notify_failure",
            )

        # Automated recovery: log the fix attempt
        fix_description = self._try_diagnose(error, error_detail)
        if fix_description:
            error_info = f"错误: {error} | 修复尝试 {new_count}: {fix_description}"
        else:
            error_info = f"错误: {error} | 重试 {new_count}"

        return Command(
            update={
                "construct_retry_count": new_count,
                "error_info": error_info,
            },
            goto="range_construct",
        )

    def _try_diagnose(self, error: str, detail: str) -> Optional[str]:
        """Attempt to diagnose and suggest a fix for the error."""
        error_lower = error.lower()

        fixes = {
            "timeout": "增加超时时间，重新下发指令",
            "connection": "检查网络连接，重新建立MCP会话",
            "resource": "检查资源配额，释放部分资源后重试",
            "permission": "检查权限配置，使用正确的凭据",
            "not found": "检查资源路径配置",
            "invalid": "验证指令格式，修正后重试",
        }

        for keyword, fix in fixes.items():
            if keyword in error_lower:
                return fix

        return None
