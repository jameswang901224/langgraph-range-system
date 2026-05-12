from typing import Optional
from pydantic import BaseModel, Field


class NetworkSegment(BaseModel):
    name: str
    cidr: str
    purpose: str


class BlueprintNode(BaseModel):
    name: str
    role: str
    ip_address: str
    os: str
    services: list[str] = Field(default_factory=list)
    vulnerabilities: list[str] = Field(default_factory=list)
    segment: str = ""


class AttackStep(BaseModel):
    phase: str
    action: str
    target: str
    tool: Optional[str] = None
    description: str = ""


class ComplianceRule(BaseModel):
    rule_id: str
    description: str
    is_violated: bool = False
    message: str = ""


class RangeBlueprint(BaseModel):
    name: str
    attack_actor: str
    target_industry: str
    description: str = ""
    network_segments: list[NetworkSegment] = Field(default_factory=list)
    nodes: list[BlueprintNode] = Field(default_factory=list)
    attack_steps: list[AttackStep] = Field(default_factory=list)
    success_criteria: list[str] = Field(default_factory=list)
    estimated_duration: str = ""
    notes: str = ""
