from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class AttackPhase(str, Enum):
    RECONNAISSANCE = "reconnaissance"
    WEAPONIZATION = "weaponization"
    DELIVERY = "delivery"
    EXPLOITATION = "exploitation"
    INSTALLATION = "installation"
    COMMAND_AND_CONTROL = "command_and_control"
    ACTIONS_ON_OBJECTIVES = "actions_on_objectives"


class WeaponInfo(BaseModel):
    name: str
    type: str
    description: str
    relevant_phases: list[AttackPhase]


class TargetInfo(BaseModel):
    industry: str
    target_type: str
    platform: Optional[str] = None
    vulnerabilities: list[str] = Field(default_factory=list)
    services: list[str] = Field(default_factory=list)


class KnowledgeData(BaseModel):
    attack_actor: str
    target_info: TargetInfo
    attack_phases: list[AttackPhase] = Field(default_factory=list)
    weapons: list[WeaponInfo] = Field(default_factory=list)
    tactics_techniques: list[str] = Field(default_factory=list)
    description: str = ""


class QueryParams(BaseModel):
    attack_actor: str
    target_industry: str
    attack_type: str
    description: str = ""
