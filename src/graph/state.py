from typing import Any, Optional
from pydantic import BaseModel, Field

from src.models.blueprint import RangeBlueprint
from src.models.knowledge import KnowledgeData, QueryParams


class RangeBuildState(BaseModel):
    # --- Input ---
    user_command: str

    # --- Knowledge query ---
    query_params: Optional[QueryParams] = None
    knowledge_data: Optional[KnowledgeData] = None
    query_retry_count: int = 0
    max_query_retries: int = 3

    # --- Blueprint ---
    blueprint: Optional[RangeBlueprint] = None
    blueprint_approved: bool = False
    blueprint_modifications: Optional[str] = None

    # --- Compliance ---
    compliance_issues: list[str] = Field(default_factory=list)
    compliance_passed: bool = False

    # --- Construction ---
    construction_result: Optional[dict[str, Any]] = None
    construct_retry_count: int = 0
    max_construct_retries: int = 3
    error_info: Optional[str] = None

    # --- Result ---
    final_message: Optional[str] = None
