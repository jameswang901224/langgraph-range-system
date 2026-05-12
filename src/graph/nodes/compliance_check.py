"""Compliance check: detect resource-intensive or prohibited operations."""

from typing import Any

from langgraph.types import Command

from src.graph.state import RangeBuildState

# Prohibited patterns that consume excessive resources or are disallowed
_PROHIBITED_PATTERNS = [
    "ddos",
    "分布式拒绝服务",
    "syn flood",
    "ping flood",
    "慢速攻击",
    "resource exhaustion",
    "大规模扫描",
    "mass scan",
    "/0",
    "0.0.0.0/0",
    "any any",
]

_RESOURCE_WARN_PATTERNS = [
    "大量主机",
    "large scale",
    "1000+",
    "10000+",
    "million",
    "百万",
]


class ComplianceCheckNode:
    """Node: check blueprint for compliance issues.

    Detects:
    - Resource-exhaustive operations (DDoS, mass scans)
    - Prohibited target ranges (/0, any any)
    - Unusually large-scale operations
    """

    def __call__(self, state: RangeBuildState) -> Command[Any]:
        if not state.blueprint:
            return Command(
                update={
                    "compliance_passed": False,
                    "compliance_issues": ["蓝图不存在，无法进行合规检测。"],
                    "final_message": "错误：蓝图不存在，无法进行合规检测。",
                },
                goto="__end__",
            )

        blueprint_text = state.blueprint.model_dump_json().lower()
        issues: list[str] = []

        # Check prohibited patterns
        for pattern in _PROHIBITED_PATTERNS:
            if pattern.lower() in blueprint_text:
                issues.append(f"检测到可能存在违规的操作: '{pattern}'，请确认")

        # Check resource warnings
        for pattern in _RESOURCE_WARN_PATTERNS:
            if pattern.lower() in blueprint_text:
                issues.append(f"检测到可能存在资源消耗过大的操作: '{pattern}'，请确认是否需要限制范围")

        if issues:
            return Command(
                update={
                    "compliance_issues": issues,
                    "compliance_passed": False,
                },
                goto="human_review",
            )

        return Command(
            update={
                "compliance_issues": [],
                "compliance_passed": True,
            },
            goto="range_construct",
        )
