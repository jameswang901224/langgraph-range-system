"""
Conditional edge routing functions for the LangGraph workflow.
Each function takes the current state and returns the next node name.
"""

from src.graph.state import RangeBuildState


def route_after_knowledge_check(state: RangeBuildState) -> str:
    """After checking knowledge completeness, decide next step."""
    if state.knowledge_data is not None and _is_knowledge_complete(state.knowledge_data):
        return "blueprint_gen"

    if state.query_retry_count < state.max_query_retries:
        return "knowledge_query"

    return "notify_incomplete"


def route_after_human_review(state: RangeBuildState) -> str:
    """After human review, decide next step."""
    if state.blueprint_approved:
        return "compliance_check"
    else:
        return "blueprint_gen"


def route_after_compliance(state: RangeBuildState) -> str:
    """After compliance check, decide next step."""
    if state.compliance_passed:
        return "range_construct"
    else:
        return "human_review"


def route_after_construction(state: RangeBuildState) -> str:
    """After range construction, decide next step."""
    if state.construction_result and state.construction_result.get("success"):
        return "notify_success"

    if state.construct_retry_count < state.max_construct_retries:
        return "error_recovery"

    return "notify_failure"


def _is_knowledge_complete(knowledge: object) -> bool:
    """Check if the knowledge data is complete enough to build a range.

    Evaluates three dimensions:
    1. Attack phases - are there enough tactical phases defined?
    2. Target info - is the target sufficiently described?
    3. Weapons/tools - are the required tools identified?
    """
    from src.models.knowledge import KnowledgeData
    if not isinstance(knowledge, KnowledgeData):
        return False

    has_phases = len(knowledge.attack_phases) >= 3
    has_weapons = len(knowledge.weapons) >= 1
    has_target_info = (
        knowledge.target_info.industry != ""
        and knowledge.target_info.target_type != ""
    )

    return has_phases and has_weapons and has_target_info
