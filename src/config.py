from dataclasses import dataclass, field


@dataclass
class Settings:
    max_query_retries: int = 3
    max_construct_retries: int = 3

    # LLM settings
    llm_model: str = "gpt-4"
    llm_temperature: float = 0.3

    # MCP endpoints (for future real system integration)
    knowledge_mcp_url: str = "http://localhost:8001/mcp"
    range_mcp_url: str = "http://localhost:8002/mcp"

    # Simulated mode
    simulation_mode: bool = True
    simulation_failure_rate: float = 0.0


settings = Settings()
