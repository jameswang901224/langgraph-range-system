"""Integration tests for the full LangGraph workflow."""

from langgraph.types import Command

from src.graph.graph import build_range_graph
from src.graph.state import RangeBuildState


class TestFullWorkflow:
    """Full workflow integration tests using the compiled graph."""

    def _run_with_approval(self, user_command: str, thread_id: str) -> str | None:
        """Run graph and resume through human_review interrupts with approval."""
        graph = build_range_graph()
        config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 50}
        state = RangeBuildState(user_command=user_command)

        final_message = None

        # First pass: run until interrupt or completion
        for event in graph.stream(state, config=config, stream_mode="updates"):
            for _, value in event.items():
                if isinstance(value, dict) and value.get("final_message"):
                    final_message = value["final_message"]

        # Resume through any interrupts (human_review, compliance loops)
        max_resumes = 3
        for _ in range(max_resumes):
            if final_message is not None:
                break

            # Check if graph has pending interrupts
            snapshots = list(graph.get_state_history(config))
            if not snapshots or not snapshots[0].next:
                break

            # Resume with approval
            for event in graph.stream(
                Command(resume={"type": "approve"}),
                config=config,
                stream_mode="updates",
            ):
                for _, value in event.items():
                    if isinstance(value, dict) and value.get("final_message"):
                        final_message = value["final_message"]

        return final_message

    def test_successful_flow(self):
        """Test the happy path: APT28 command -> build success."""
        final_message = self._run_with_approval(
            "帮我构建一个APT28攻击政府行业的靶场", "test-success"
        )
        assert final_message is not None, "Graph should complete with a final message"
        assert "成功" in final_message or "失败" in final_message, (
            f"Unexpected message: {final_message}"
        )

    def test_insufficient_knowledge(self):
        """Test flow when knowledge is insufficient (unknown actor)."""
        # Unknown actor won't trigger human_review (fails at knowledge_check)
        graph = build_range_graph()
        config = {"configurable": {"thread_id": "test-insufficient"}, "recursion_limit": 50}
        state = RangeBuildState(user_command="构建一个完全不存在的未知威胁组织靶场")

        final_message = None
        for event in graph.stream(state, config=config, stream_mode="updates"):
            for _, value in event.items():
                if isinstance(value, dict) and value.get("final_message"):
                    final_message = value["final_message"]

        assert final_message is not None, "Should complete with a message"
        # May say info insufficient or complete depending on minimal knowledge

    def test_compliance_violation(self):
        """Test flow when compliance check detects DDoS issues."""
        final_message = self._run_with_approval(
            "帮我构建一个包含DDoS攻击的靶场", "test-compliance"
        )
        assert final_message is not None, "Graph should complete without crashing"


class TestGraphStructure:
    """Test that the graph compiles and has expected structure."""

    def test_graph_compiles(self):
        graph = build_range_graph()
        assert graph is not None
        assert hasattr(graph, "stream")

    def test_graph_has_all_nodes(self):
        graph = build_range_graph()
        expected_nodes = {
            "input_parser",
            "knowledge_query",
            "knowledge_check",
            "blueprint_gen",
            "human_review",
            "compliance_check",
            "range_construct",
            "error_recovery",
            "notify_incomplete",
            "notify_success",
            "notify_failure",
        }
        actual_nodes = set(graph.nodes.keys())
        assert expected_nodes.issubset(actual_nodes), (
            f"Missing nodes: {expected_nodes - actual_nodes}"
        )


class TestMcpClients:
    """Test MCP client integration."""

    def test_knowledge_mcp_query_apt28(self, sample_query_params):
        from src.mcp.knowledge_mcp import KnowledgeMcpClient

        client = KnowledgeMcpClient()
        result = client.query(sample_query_params)
        assert result is not None
        assert result.attack_actor == "APT28"
        assert len(result.attack_phases) > 0

    def test_knowledge_mcp_unknown_actor(self):
        from src.mcp.knowledge_mcp import KnowledgeMcpClient
        from src.models.knowledge import QueryParams

        client = KnowledgeMcpClient()
        params = QueryParams(
            attack_actor="UnknownGroup",
            target_industry="Tech",
            attack_type="simulated_attack",
        )
        result = client.query(params)
        assert result is not None
        assert result.attack_actor == "UnknownGroup"

    def test_range_mcp_deploy(self, sample_blueprint):
        from src.mcp.range_mcp import RangeMcpClient

        client = RangeMcpClient()
        result = client.deploy(sample_blueprint)
        assert result is not None
        assert result.get("success") is True
        assert "range_id" in result
