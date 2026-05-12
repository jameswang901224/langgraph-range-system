"""Abstract base class for MCP clients.

MCP (Model Context Protocol) clients communicate with external systems.
In this project, we use simulated clients that can be swapped for real
MCP implementations when connecting to actual knowledge graph or range systems.
"""

from abc import ABC, abstractmethod
from typing import Any


class McpClientBase(ABC):
    """Abstract MCP client base."""

    @abstractmethod
    def connect(self) -> bool:
        """Establish connection to the MCP server."""
        ...

    @abstractmethod
    def send_request(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Send a request to the MCP server."""
        ...

    @abstractmethod
    def disconnect(self) -> None:
        """Close the connection."""
        ...
