"""Simulated knowledge graph MCP client.

In production, this would connect to a real knowledge graph MCP Server
to query ATT&CK tactics, techniques, threat actor profiles, etc.
"""

from typing import Any
from src.mcp.base import McpClientBase
from src.models.knowledge import (
    AttackPhase,
    KnowledgeData,
    QueryParams,
    TargetInfo,
    WeaponInfo,
)

# Pre-simulated knowledge data for common threat actors
_SIMULATED_KNOWLEDGE: dict[str, KnowledgeData] = {
    "apt28": KnowledgeData(
        attack_actor="APT28",
        target_info=TargetInfo(
            industry="Government",
            target_type="government_network",
            platform="Windows Server 2019 + Exchange 2016",
            vulnerabilities=[
                "CVE-2023-23397 (Exchange 权限提升)",
                "CVE-2021-26855 (Exchange SSRF)",
                "CVE-2021-34473 (Exchange 远程代码执行)",
            ],
            services=[
                "Microsoft Exchange (HTTPS/443)",
                "RDP (3389)",
                "DNS (53)",
                "SMB (445)",
            ],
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
                description="APT28的模块化恶意软件框架，支持信息窃取和远程控制",
                relevant_phases=[AttackPhase.DELIVERY, AttackPhase.INSTALLATION],
            ),
            WeaponInfo(
                name="Zebrocy",
                type="malware",
                description="APT28的Delphi恶意软件，用于初始访问和信息窃取",
                relevant_phases=[AttackPhase.WEAPONIZATION, AttackPhase.DELIVERY],
            ),
            WeaponInfo(
                name="X-Agent",
                type="backdoor",
                description="APT28的跨平台后门程序，支持C2通信和远程命令执行",
                relevant_phases=[AttackPhase.INSTALLATION, AttackPhase.COMMAND_AND_CONTROL, AttackPhase.ACTIONS_ON_OBJECTIVES],
            ),
            WeaponInfo(
                name="X-Tunnel",
                type="proxy_tool",
                description="APT28的隧道工具，用于代理网络流量和绕过防火墙",
                relevant_phases=[AttackPhase.COMMAND_AND_CONTROL],
            ),
        ],
        tactics_techniques=[
            "T1566.001 - Spearphishing Attachment",
            "T1204.002 - User Execution: Malicious File",
            "T1059.003 - Command and Scripting Interpreter: Windows Command Shell",
            "T1071.001 - Application Layer Protocol: Web Protocols",
            "T1573.001 - Encrypted Channel: Symmetric Cryptography",
            "T1005 - Data from Local System",
        ],
        description="APT28（又称Fancy Bear、Sofacy）是一个被认为与俄罗斯GRU第85总部的特殊技术中心(GTsST)有关的APT组织，主要针对政府、军事目标进行间谍活动。",
    ),
    "lazarus": KnowledgeData(
        attack_actor="Lazarus Group",
        target_info=TargetInfo(
            industry="Finance",
            target_type="financial_institution",
            platform="Windows/Linux",
            vulnerabilities=["CVE-2021-44228", "CVE-2022-22965"],
            services=["web", "database", "file_server"],
        ),
        attack_phases=[
            AttackPhase.RECONNAISSANCE,
            AttackPhase.WEAPONIZATION,
            AttackPhase.DELIVERY,
            AttackPhase.EXPLOITATION,
            AttackPhase.COMMAND_AND_CONTROL,
            AttackPhase.ACTIONS_ON_OBJECTIVES,
        ],
        weapons=[
            WeaponInfo(
                name="MATA",
                type="malware_framework",
                description="Lazarus使用的多阶段恶意软件框架",
                relevant_phases=[AttackPhase.INSTALLATION, AttackPhase.COMMAND_AND_CONTROL, AttackPhase.ACTIONS_ON_OBJECTIVES],
            ),
        ],
        tactics_techniques=[
            "T1566 - Phishing",
            "T1204 - User Execution",
            "T1055 - Process Injection",
            "T1027 - Obfuscated Files or Information",
        ],
        description="Lazarus Group是一个被认为与朝鲜有关的APT组织，以金融攻击和加密货币盗窃著称。",
    ),
}


class KnowledgeMcpClient(McpClientBase):
    """Simulated knowledge graph MCP client."""

    def __init__(self):
        self._connected = False

    def connect(self) -> bool:
        self._connected = True
        return True

    def send_request(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
        if action == "query_knowledge":
            actor = payload.get("attack_actor", "").lower()
            for key, data in _SIMULATED_KNOWLEDGE.items():
                if key in actor:
                    return {"success": True, "data": data.model_dump()}
            return {"success": False, "error": "未找到相关威胁情报"}

        if action == "query_if_more":
            return {"success": True, "data": {"message": "无更多数据"}}

        return {"success": False, "error": f"未知动作: {action}"}

    def disconnect(self) -> None:
        self._connected = False

    def query(self, params: QueryParams) -> KnowledgeData:
        """High-level query: get knowledge data for query params."""
        self.connect()
        payload = {
            "attack_actor": params.attack_actor,
            "target_industry": params.target_industry,
            "attack_type": params.attack_type,
        }
        result = self.send_request("query_knowledge", payload)
        self.disconnect()

        if result.get("success") and result.get("data"):
            return KnowledgeData(**result["data"])

        # Return minimal knowledge for unknown actors
        return KnowledgeData(
            attack_actor=params.attack_actor,
            target_info=TargetInfo(
                industry=params.target_industry,
                target_type="generic",
            ),
            attack_phases=[
                AttackPhase.RECONNAISSANCE,
                AttackPhase.WEAPONIZATION,
                AttackPhase.DELIVERY,
                AttackPhase.EXPLOITATION,
            ],
            weapons=[],
            description=f"{params.attack_actor} 针对 {params.target_industry} 的模拟攻击场景",
        )
