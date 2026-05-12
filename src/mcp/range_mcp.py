"""Simulated range system MCP client.

In production, this would connect to a real range orchestration system
(Harness or similar) via MCP to deploy actual range environments.
"""

import random
from typing import Any

from src.config import settings
from src.mcp.base import McpClientBase
from src.models.blueprint import RangeBlueprint


class RangeMcpClient(McpClientBase):
    """Simulated range deployment MCP client."""

    def __init__(self):
        self._connected = False
        self._deploy_count = 0

    def connect(self) -> bool:
        self._connected = True
        return True

    def send_request(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
        if action == "deploy_range":
            self._deploy_count += 1
            blueprint: dict = payload.get("blueprint", {})

            # Simulate deployment result based on configuration
            if settings.simulation_failure_rate > 0:
                if random.random() < settings.simulation_failure_rate:
                    return {
                        "success": False,
                        "error": "deployment_timeout",
                        "detail": f"部署超时 (attempt {self._deploy_count})",
                    }

            range_id = f"range-{hash(str(blueprint)) % 10000:04d}"
            return {
                "success": True,
                "range_id": range_id,
                "detail": {
                    "range_id": range_id,
                    "status": "deployed",
                    "access_info": {
                        "vpn_endpoint": f"vpn.{range_id}.range.internal",
                        "ssh_user": "admin",
                        "ssh_port": 2222,
                    },
                    "nodes_count": len(blueprint.get("nodes", [])),
                    "estimated_duration": blueprint.get("estimated_duration", "N/A"),
                },
            }

        if action == "check_status":
            return {"success": True, "status": "running"}

        if action == "destroy_range":
            return {"success": True, "range_id": payload.get("range_id", "")}

        return {"success": False, "error": f"未知动作: {action}"}

    def disconnect(self) -> None:
        self._connected = False

    def deploy(self, blueprint: RangeBlueprint) -> dict[str, Any]:
        """High-level deploy: send blueprint to range orchestration system."""
        self.connect()
        payload = {"blueprint": blueprint.model_dump()}
        result = self.send_request("deploy_range", payload)
        self.disconnect()
        return result
