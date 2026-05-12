"""Unit tests for individual graph nodes."""

import pytest

from src.graph.conditions import (
    _is_knowledge_complete,
    route_after_knowledge_check,
    route_after_human_review,
    route_after_compliance,
    route_after_construction,
)
from src.graph.nodes.input_parser import InputParserNode
from src.graph.nodes.knowledge_query import KnowledgeQueryNode
from src.graph.nodes.knowledge_check import KnowledgeCheckNode
from src.graph.nodes.blueprint_gen import BlueprintGenNode
from src.graph.nodes.compliance_check import ComplianceCheckNode
from src.graph.nodes.range_construct import RangeConstructNode
from src.graph.nodes.error_recovery import ErrorRecoveryNode
from src.graph.state import RangeBuildState


class TestKnowledgeCheck:
    def test_complete_knowledge(self, complete_knowledge):
        assert _is_knowledge_complete(complete_knowledge) is True

    def test_incomplete_knowledge(self, incomplete_knowledge):
        assert _is_knowledge_complete(incomplete_knowledge) is False

    def test_none_knowledge(self):
        assert _is_knowledge_complete(None) is False

    def test_empty_weapons(self, complete_knowledge):
        complete_knowledge.weapons = []
        assert _is_knowledge_complete(complete_knowledge) is False


class TestConditionalRouting:
    def test_route_knowledge_complete(self, complete_knowledge):
        state = RangeBuildState(
            user_command="test",
            knowledge_data=complete_knowledge,
        )
        assert route_after_knowledge_check(state) == "blueprint_gen"

    def test_route_knowledge_incomplete_can_retry(self, incomplete_knowledge):
        state = RangeBuildState(
            user_command="test",
            knowledge_data=incomplete_knowledge,
            query_retry_count=0,
            max_query_retries=3,
        )
        assert route_after_knowledge_check(state) == "knowledge_query"

    def test_route_knowledge_incomplete_exhausted(self, incomplete_knowledge):
        state = RangeBuildState(
            user_command="test",
            knowledge_data=incomplete_knowledge,
            query_retry_count=3,
            max_query_retries=3,
        )
        assert route_after_knowledge_check(state) == "notify_incomplete"

    def test_route_human_approved(self):
        state = RangeBuildState(
            user_command="test",
            blueprint_approved=True,
        )
        assert route_after_human_review(state) == "compliance_check"

    def test_route_human_not_approved(self):
        state = RangeBuildState(
            user_command="test",
            blueprint_approved=False,
        )
        assert route_after_human_review(state) == "blueprint_gen"

    def test_route_compliance_passed(self):
        state = RangeBuildState(
            user_command="test",
            compliance_passed=True,
        )
        assert route_after_compliance(state) == "range_construct"

    def test_route_compliance_failed(self):
        state = RangeBuildState(
            user_command="test",
            compliance_passed=False,
        )
        assert route_after_compliance(state) == "human_review"

    def test_route_construction_success(self):
        state = RangeBuildState(
            user_command="test",
            construction_result={"success": True},
        )
        assert route_after_construction(state) == "notify_success"

    def test_route_construction_failure_can_retry(self):
        state = RangeBuildState(
            user_command="test",
            construction_result={"success": False},
            construct_retry_count=0,
            max_construct_retries=3,
        )
        assert route_after_construction(state) == "error_recovery"

    def test_route_construction_failure_exhausted(self):
        state = RangeBuildState(
            user_command="test",
            construction_result={"success": False},
            construct_retry_count=3,
            max_construct_retries=3,
        )
        assert route_after_construction(state) == "notify_failure"


class TestInputParser:
    def test_parse_apt28_command(self):
        node = InputParserNode()
        state = RangeBuildState(user_command="帮我构建一个APT28攻击政府行业的靶场")
        result = state.model_copy()
        result.query_params = node(state).update.get("query_params")
        assert result.query_params is not None
        assert "APT28" in result.query_params.attack_actor
        assert result.query_params.target_industry == "Government"
        assert result.query_params.attack_type == "apt_attack"

    def test_parse_empty_command(self):
        node = InputParserNode()
        state = RangeBuildState(user_command="")
        result = node(state)
        assert result.update.get("final_message") is not None

    def test_parse_generic_command(self):
        node = InputParserNode()
        state = RangeBuildState(user_command="构建一个金融行业钓鱼攻击靶场")
        result = state.model_copy()
        result.query_params = node(state).update.get("query_params")
        assert result.query_params is not None
        assert result.query_params.target_industry == "Finance"


class TestBlueprintGen:
    def test_generate_from_complete_knowledge(self, complete_knowledge):
        node = BlueprintGenNode()
        state = RangeBuildState(
            user_command="test",
            knowledge_data=complete_knowledge,
        )
        result = node(state)
        blueprint = result.update.get("blueprint")
        assert blueprint is not None
        assert blueprint.attack_actor == "APT28"
        assert len(blueprint.attack_steps) > 0
        assert len(blueprint.network_segments) > 0
        assert len(blueprint.nodes) > 0

    def test_generate_with_modifications(self, complete_knowledge):
        node = BlueprintGenNode()
        state = RangeBuildState(
            user_command="test",
            knowledge_data=complete_knowledge,
            blueprint_modifications="增加内网分段",
        )
        result = node(state)
        assert result.update.get("blueprint") is not None


class TestComplianceCheck:
    def test_clean_blueprint_passes(self, sample_blueprint):
        node = ComplianceCheckNode()
        state = RangeBuildState(
            user_command="test",
            blueprint=sample_blueprint,
        )
        result = node(state)
        assert result.update.get("compliance_passed") is True
        assert len(result.update.get("compliance_issues", [])) == 0

    def test_blueprint_with_ddos_fails(self, sample_blueprint):
        sample_blueprint.notes = "包含DDoS攻击模拟"
        node = ComplianceCheckNode()
        state = RangeBuildState(
            user_command="test",
            blueprint=sample_blueprint,
        )
        result = node(state)
        assert result.update.get("compliance_passed") is False
        assert len(result.update.get("compliance_issues", [])) > 0

    def test_no_blueprint(self):
        node = ComplianceCheckNode()
        state = RangeBuildState(user_command="test")
        result = node(state)
        assert result.update.get("compliance_passed") is False


class TestErrorRecovery:
    def test_first_recovery_attempt(self):
        node = ErrorRecoveryNode()
        state = RangeBuildState(
            user_command="test",
            construction_result={"success": False, "error": "timeout"},
            construct_retry_count=0,
            max_construct_retries=3,
        )
        result = node(state)
        assert result.update.get("construct_retry_count") == 1
        assert "重试" not in result.update.get("final_message", "")

    def test_exhausted_retries(self):
        node = ErrorRecoveryNode()
        state = RangeBuildState(
            user_command="test",
            construction_result={"success": False, "error": "timeout", "detail": "连接超时"},
            construct_retry_count=2,
            max_construct_retries=3,
        )
        result = node(state)
        assert result.update.get("construct_retry_count") == 3
        assert "熔断" in result.update.get("final_message", "")

    def test_unknown_error(self):
        node = ErrorRecoveryNode()
        state = RangeBuildState(
            user_command="test",
            construction_result={"success": False, "error": "unknown_error"},
            construct_retry_count=0,
            max_construct_retries=3,
        )
        result = node(state)
        assert result.update.get("construct_retry_count") == 1
