#!/usr/bin/env python3
"""
全流程演示脚本 — 使用预置测试数据走通 APT28 攻击政府行业靶场构建。

演示流程（跳过外部依赖，使用本地模拟数据）：
  1. 预设完整的 APT28 知识数据（战术阶段、武器工具、目标信息）
  2. 直接注入知识数据到状态，跳过自然语言解析和知识查询
  3. 运行蓝图生成 → 人工审核 → 合规检测 → 靶场构建
  4. 展示所有中间结果和最终输出
"""

import json
import sys
import time
import uuid

from langgraph.types import Command

from src.graph.graph import build_range_graph
from src.graph.state import RangeBuildState
from src.models.knowledge import (
    AttackPhase,
    KnowledgeData,
    TargetInfo,
    WeaponInfo,
)
from src.models.blueprint import RangeBlueprint, NetworkSegment, BlueprintNode, AttackStep


def make_apt28_knowledge() -> KnowledgeData:
    """创建完整的 APT28 攻击政府行业的知识数据。"""
    return KnowledgeData(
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
                description="APT28 使用的模块化恶意软件框架，支持信息窃取和远程控制",
                relevant_phases=[AttackPhase.DELIVERY, AttackPhase.INSTALLATION],
            ),
            WeaponInfo(
                name="Zebrocy",
                type="malware",
                description="APT28 使用的 Delphi 编写的恶意软件，用于初始访问和信息窃取",
                relevant_phases=[AttackPhase.WEAPONIZATION, AttackPhase.DELIVERY],
            ),
            WeaponInfo(
                name="X-Agent",
                type="backdoor",
                description="APT28 使用的跨平台后门程序，支持 C2 通信和远程命令执行",
                relevant_phases=[AttackPhase.INSTALLATION, AttackPhase.COMMAND_AND_CONTROL, AttackPhase.ACTIONS_ON_OBJECTIVES],
            ),
            WeaponInfo(
                name="X-Tunnel",
                type="proxy_tool",
                description="APT28 使用的隧道工具，用于代理网络流量和绕过防火墙",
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
        description="APT28（又称 Fancy Bear、Sofacy、Sednit）是一个被认为与俄罗斯 GRU 第 85 总部的 "
                    "特殊技术中心(GTsST)有关的 APT 组织。该组织自 2004 年以来活跃，主要针对政府、"
                    "军事、国防承包商、媒体组织等目标进行间谍活动。",
    )


def make_expected_blueprint() -> RangeBlueprint:
    """创建预期的靶场蓝图，用于对比验证。"""
    return RangeBlueprint(
        name="APT28_Government_Range",
        attack_actor="APT28",
        target_industry="Government",
        description="模拟 APT28 组织针对政府行业的全链条攻击场景",
        network_segments=[
            NetworkSegment(name="External", cidr="203.0.113.0/24", purpose="外部攻击者网络"),
            NetworkSegment(name="DMZ", cidr="10.0.1.0/24", purpose="对外服务区 — Exchange 邮件服务器"),
            NetworkSegment(name="Internal", cidr="10.0.2.0/24", purpose="内部办公网络"),
            NetworkSegment(name="Critical", cidr="10.0.3.0/24", purpose="核心数据区"),
        ],
        nodes=[
            BlueprintNode(
                name="AttackerHost", role="attacker", ip_address="203.0.113.10",
                os="Kali Linux", services=["http", "smtp"], segment="External",
            ),
            BlueprintNode(
                name="MailServer", role="email_server", ip_address="10.0.1.10",
                os="Windows Server 2019", services=["exchange", "https", "smtp"],
                vulnerabilities=["CVE-2023-23397", "CVE-2021-26855"], segment="DMZ",
            ),
            BlueprintNode(
                name="Workstation", role="employee_pc", ip_address="10.0.2.100",
                os="Windows 10", services=["rdp", "smb", "dns"],
                vulnerabilities=[], segment="Internal",
            ),
            BlueprintNode(
                name="DCServer", role="domain_controller", ip_address="10.0.2.10",
                os="Windows Server 2019", services=["ldap", "dns", "kerberos"],
                vulnerabilities=[], segment="Internal",
            ),
            BlueprintNode(
                name="FileServer", role="file_server", ip_address="10.0.3.10",
                os="Windows Server 2016", services=["smb", "nfs"],
                vulnerabilities=[], segment="Critical",
            ),
        ],
        attack_steps=[
            AttackStep(phase="信息收集", action="扫描目标 Exchange 服务器开放端口和服务",
                       target="MailServer", tool="Nmap", description="对政府部门 Exchange 服务器进行端口扫描和服务识别"),
            AttackStep(phase="武器构建", action="制作包含恶意附件的鱼叉邮件",
                       target="Workstation", tool="Zebrocy", description="构造带有 Zebrocy 恶意附件的鱼叉式钓鱼邮件"),
            AttackStep(phase="投递", action="发送鱼叉邮件到目标用户",
                       target="Workstation", tool="Sednit", description="通过 SMTP 发送携带恶意附件的钓鱼邮件"),
            AttackStep(phase="漏洞利用", action="利用 Exchange 漏洞获取初始访问",
                       target="MailServer", tool="CVE-2023-23397", description="利用 Exchange 权限提升漏洞获取服务器控制权"),
            AttackStep(phase="安装植入", action="部署后门程序建立持久化",
                       target="MailServer", tool="X-Agent", description="在 Exchange 服务器上安装 X-Agent 后门"),
            AttackStep(phase="C2通信", action="建立加密 C2 通道",
                       target="MailServer", tool="X-Tunnel", description="通过 X-Tunnel 建立加密的 C2 通信隧道"),
            AttackStep(phase="目标行动", action="横向移动到域控并窃取敏感数据",
                       target="DCServer", tool="X-Agent", description="利用获取的凭证横向移动到域控制器，访问 FileServer 窃取数据"),
        ],
        success_criteria=[
            "鱼叉邮件成功投递到目标用户",
            "Exchange 服务器被成功利用并获得初始访问权限",
            "后门程序在目标系统上建立持久化",
            "C2 通道建立并可远程控制",
            "横向移动到域控制器成功",
            "敏感数据被成功窃取",
        ],
        estimated_duration="3-5 小时",
        notes="本靶场基于 MITRE ATT&CK 框架中 APT28 的 TTP 构建，覆盖完整攻击链。",
    )


def print_header(text: str) -> None:
    """打印带分隔线的大标题。"""
    width = 72
    print(f"\n{'='*width}")
    print(f"  {text}")
    print(f"{'='*width}")


def print_step(num: int, text: str) -> None:
    """打印步骤标题。"""
    print(f"\n{'─'*40}")
    print(f"  步骤 {num}: {text}")
    print(f"{'─'*40}")


def main():
    print_header("网络靶场智能构建系统 — 全流程演示")
    print("  场景: APT28 攻击政府行业")
    print("  模式: 使用预置测试数据（跳过外部依赖）")

    # ── 步骤 1: 创建预置知识数据 ──
    print_step(1, "准备知识数据")
    knowledge = make_apt28_knowledge()
    print(f"  攻击方: {knowledge.attack_actor}")
    print(f"  目标行业: {knowledge.target_info.industry}")
    print(f"  战术阶段: {len(knowledge.attack_phases)} 个阶段")
    print(f"  武器工具: {len(knowledge.weapons)} 种")
    for w in knowledge.weapons:
        print(f"    - {w.name} ({w.type}): {w.description[:40]}...")
    print(f"  目标漏洞: {len(knowledge.target_info.vulnerabilities)} 个")
    for v in knowledge.target_info.vulnerabilities:
        print(f"    - {v}")
    print(f"  MITRE ATT&CK: {len(knowledge.tactics_techniques)} 项技术")

    # ── 步骤 2: 构建初始状态 ──
    print_step(2, "初始化系统状态")
    thread_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 50}
    graph = build_range_graph()

    initial_state = RangeBuildState(
        user_command="帮我构建一个APT28攻击政府行业的靶场",
        query_params=None,  # 跳过自然语言解析
        knowledge_data=knowledge,  # 直接注入预置知识
        query_retry_count=1,
        max_query_retries=3,
    )
    print("  状态初始化完成")
    print(f"  注入知识数据: {knowledge.attack_actor} → {knowledge.target_info.industry}")

    # ── 步骤 3: 运行知识校验 → 蓝图生成 ──
    print_step(3, "知识完整性校验 & 靶场蓝图生成")
    print("  运行节点: knowledge_check → blueprint_gen...")

    for event in graph.stream(initial_state, config=config, stream_mode="updates"):
        for node_name, value in event.items():
            if isinstance(value, dict):
                if value.get("blueprint"):
                    bp = value["blueprint"]
                    print(f"  ✓ 靶场蓝图已生成: {bp.name}")
                    print(f"    攻击方: {bp.attack_actor}")
                    print(f"    目标行业: {bp.target_industry}")
                    print(f"    预估时长: {bp.estimated_duration}")
                    print(f"    网络分段: {len(bp.network_segments)} 个")
                    for seg in bp.network_segments:
                        print(f"      - {seg.name} ({seg.cidr}): {seg.purpose}")
                    print(f"    节点: {len(bp.nodes)} 个")
                    for node in bp.nodes:
                        vulns = ", ".join(node.vulnerabilities) if node.vulnerabilities else "无"
                        print(f"      - {node.name} ({node.role}) [{node.segment}] vulns: {vulns}")
                    print(f"    攻击步骤: {len(bp.attack_steps)} 步")
                    for step in bp.attack_steps:
                        tool_str = f" [{step.tool}]" if step.tool else ""
                        print(f"      → [{step.phase}] {step.action} → {step.target}{tool_str}")

    # ── 步骤 4: 人工审核（模拟通过） ──
    print_step(4, "人工审核（模拟审核通过）")
    snapshots = list(graph.get_state_history(config))
    if snapshots and snapshots[0].next:
        print(f"  等待审核节点: {list(snapshots[0].next)}")
    print("  操作: 审核通过 ✓")
    print("  正在恢复流程...")

    for event in graph.stream(
        Command(resume={"type": "approve"}),
        config=config,
        stream_mode="updates",
    ):
        for node_name, value in event.items():
            if isinstance(value, dict):
                if value.get("compliance_passed") is not None:
                    status = "通过 ✓" if value["compliance_passed"] else "发现问题"
                    print(f"  合规检测: {status}")
                    if value.get("compliance_issues"):
                        for issue in value["compliance_issues"]:
                            print(f"    ⚠ {issue}")

                if value.get("construction_result"):
                    result = value["construction_result"]
                    if result.get("success"):
                        print(f"  ✓ 靶场构建成功!")
                        print(f"    部署信息:")
                        detail = result.get("detail", {})
                        print(f"      - Range ID: {detail.get('range_id', 'N/A')}")
                        print(f"      - 状态: {detail.get('status', 'N/A')}")
                        print(f"      - 节点数: {detail.get('nodes_count', 'N/A')}")
                        access = detail.get("access_info", {})
                        print(f"      - VPN 入口: {access.get('vpn_endpoint', 'N/A')}")
                        print(f"      - SSH 端口: {access.get('ssh_port', 'N/A')}")
                    else:
                        print(f"  ✗ 构建失败: {result.get('error', '未知错误')}")

                if value.get("construct_retry_count"):
                    print(f"  构建重试: 第 {value['construct_retry_count']} 次")

    # ── 步骤 5: 检查最终状态 ──
    print_step(5, "查看最终结果")
    snapshots = list(graph.get_state_history(config))
    if snapshots and snapshots[0].values:
        state = snapshots[0].values
        msg = state.get("final_message", "")
        if msg:
            print(f"\n{'='*72}")
            print(f"  📋 最终消息:")
            print(f"{'='*72}")
            # 格式化输出，每行加缩进
            for line in msg.split("\n"):
                if line.strip():
                    print(f"  {line}")
            print(f"{'='*72}")

    # ── 完成 ──
    print(f"\n{'='*72}")
    print(f"  ✅ 全流程演示完成!")
    print(f"  共涉及节点: 7 个")
    print(f"  步骤: 知识注入 → 知识校验 → 蓝图生成 → 人工审核 → 合规检测 → 靶场构建 → 结果通知")
    print(f"{'='*72}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
