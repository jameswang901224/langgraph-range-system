"""Shared fixtures for tests."""

import pytest

from src.models.blueprint import AttackStep, BlueprintNode, NetworkSegment, RangeBlueprint
from src.models.knowledge import (
    AttackPhase,
    KnowledgeData,
    QueryParams,
    TargetInfo,
    WeaponInfo,
)


@pytest.fixture
def sample_query_params() -> QueryParams:
    return QueryParams(
        attack_actor="APT28",
        target_industry="Government",
        attack_type="apt_attack",
        description="APT28攻击政府行业靶场",
    )


@pytest.fixture
def complete_knowledge() -> KnowledgeData:
    return KnowledgeData(
        attack_actor="APT28",
        target_info=TargetInfo(
            industry="Government",
            target_type="government_network",
            platform="Windows",
            vulnerabilities=["CVE-2023-23397"],
            services=["exchange", "http"],
        ),
        attack_phases=[
            AttackPhase.RECONNAISSANCE,
            AttackPhase.WEAPONIZATION,
            AttackPhase.DELIVERY,
            AttackPhase.EXPLOITATION,
            AttackPhase.INSTALLATION,
            AttackPhase.COMMAND_AND_CONTROL,
            AttackPhase.ACTIONS_ON_OBJECTIVES,
        ],
        weapons=[
            WeaponInfo(
                name="Sednit",
                type="malware",
                description="APT28恶意软件",
                relevant_phases=[AttackPhase.DELIVERY, AttackPhase.INSTALLATION],
            ),
        ],
        tactics_techniques=["T1566 - Phishing"],
        description="APT28测试数据",
    )


@pytest.fixture
def incomplete_knowledge() -> KnowledgeData:
    return KnowledgeData(
        attack_actor="Unknown",
        target_info=TargetInfo(
            industry="General",
            target_type="generic",
        ),
        attack_phases=[AttackPhase.RECONNAISSANCE],
        weapons=[],
        description="不完整知识",
    )


@pytest.fixture
def sample_blueprint() -> RangeBlueprint:
    return RangeBlueprint(
        name="APT28_Range",
        attack_actor="APT28",
        target_industry="Government",
        network_segments=[
            NetworkSegment(name="DMZ", cidr="10.0.1.0/24", purpose="外部可达区域"),
        ],
        nodes=[
            BlueprintNode(
                name="WebServer",
                role="web_server",
                ip_address="10.0.1.10",
                os="Linux",
                segment="DMZ",
            ),
        ],
        attack_steps=[
            AttackStep(phase="reconnaissance", action="扫描", target="WebServer"),
        ],
        success_criteria=["攻击链完成"],
        estimated_duration="2小时",
    )
