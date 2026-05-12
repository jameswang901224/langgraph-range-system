"""Generate a structured range blueprint from knowledge data."""

import json
import os
from typing import Any, Optional

from langgraph.types import Command

from src.graph.state import RangeBuildState
from src.models.blueprint import (
    AttackStep,
    BlueprintNode,
    NetworkSegment,
    RangeBlueprint,
)
from src.models.knowledge import KnowledgeData


def _llm_generate_blueprint(
    knowledge: KnowledgeData,
    modifications: Optional[str] = None,
) -> Optional[RangeBlueprint]:
    """Try to generate blueprint using LLM."""
    api_key = os.getenv("OPENAI_API_KEY") or os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        return None

    prompt = f"""Based on the following knowledge, generate a network range blueprint as JSON.
Knowledge:
- Attack Actor: {knowledge.attack_actor}
- Target Industry: {knowledge.target_info.industry}
- Attack Phases: {[p.value for p in knowledge.attack_phases]}
- Weapons: {[w.name for w in knowledge.weapons]}
- Techniques: {knowledge.tactics_techniques}
"""
    if modifications:
        prompt += f"\nUser modifications: {modifications}\n"

    prompt += """\nReturn JSON with this structure:
{
  "name": "...",
  "network_segments": [{"name": "...", "cidr": "...", "purpose": "..."}],
  "nodes": [{"name": "...", "role": "...", "ip_address": "...", "os": "...", "services": [...], "vulnerabilities": [...], "segment": "..."}],
  "attack_steps": [{"phase": "...", "action": "...", "target": "...", "tool": "..."}],
  "success_criteria": [...],
  "estimated_duration": "...",
  "notes": "..."
}"""

    try:
        if os.getenv("OPENAI_API_KEY"):
            from openai import OpenAI
            client = OpenAI()
            resp = client.chat.completions.create(
                model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                response_format={"type": "json_object"},
            )
            data = json.loads(resp.choices[0].message.content)
            return _parse_blueprint(data, knowledge)
    except Exception:
        pass

    try:
        if os.getenv("ANTHROPIC_API_KEY"):
            from anthropic import Anthropic
            client = Anthropic()
            resp = client.messages.create(
                model="claude-sonnet-4-20250506",
                max_tokens=2000,
                messages=[{"role": "user", "content": prompt}],
            )
            data = json.loads(resp.content[0].text)
            return _parse_blueprint(data, knowledge)
    except Exception:
        pass

    return None


def _parse_blueprint(data: dict, knowledge: KnowledgeData) -> RangeBlueprint:
    segments = [NetworkSegment(**s) for s in data.get("network_segments", [])]
    nodes = [BlueprintNode(**n) for n in data.get("nodes", [])]
    steps = [AttackStep(**s) for s in data.get("attack_steps", [])]
    return RangeBlueprint(
        name=data.get("name", f"{knowledge.attack_actor}_Range"),
        attack_actor=knowledge.attack_actor,
        target_industry=knowledge.target_info.industry,
        network_segments=segments,
        nodes=nodes,
        attack_steps=steps,
        success_criteria=data.get("success_criteria", []),
        estimated_duration=data.get("estimated_duration", "N/A"),
        notes=data.get("notes", ""),
    )


def _rule_based_blueprint(knowledge: KnowledgeData) -> RangeBlueprint:
    """Fallback deterministic blueprint generator."""
    seg_dmz = NetworkSegment(name="DMZ", cidr="10.0.1.0/24", purpose="外部可达区域")
    seg_internal = NetworkSegment(name="Internal", cidr="10.0.2.0/24", purpose="内部网络")

    target = knowledge.target_info
    nodes_list = [
        BlueprintNode(
            name="WebServer",
            role="web_server",
            ip_address="10.0.1.10",
            os="Linux",
            services=target.services or ["http", "https"],
            vulnerabilities=target.vulnerabilities,
            segment="DMZ",
        ),
        BlueprintNode(
            name="InternalHost",
            role="workstation",
            ip_address="10.0.2.100",
            os="Windows",
            services=target.services or [],
            segment="Internal",
        ),
    ]

    steps = []
    phase_map = {
        "reconnaissance": "信息收集",
        "weaponization": "武器构建",
        "delivery": "投递",
        "exploitation": "漏洞利用",
        "installation": "安装植入",
        "command_and_control": "C2通信",
        "actions_on_objectives": "目标行动",
    }
    for phase in knowledge.attack_phases:
        tool_name = ""
        matching_weapons = [w for w in knowledge.weapons if phase in w.relevant_phases]
        if matching_weapons:
            tool_name = matching_weapons[0].name
        steps.append(AttackStep(
            phase=phase_map.get(phase.value, phase.value),
            action=f"执行{phase_map.get(phase.value, phase.value)}阶段攻击",
            target=nodes_list[0].name if phase in ("reconnaissance", "delivery", "exploitation") else nodes_list[1].name,
            tool=tool_name or None,
            description=f"{knowledge.attack_actor} 对 {knowledge.target_info.industry} 的 {phase_map.get(phase.value, phase.value)}攻击步骤",
        ))

    return RangeBlueprint(
        name=f"{knowledge.attack_actor}_Range",
        attack_actor=knowledge.attack_actor,
        target_industry=knowledge.target_info.industry,
        network_segments=[seg_dmz, seg_internal],
        nodes=nodes_list,
        attack_steps=steps,
        success_criteria=[
            f"成功模拟{knowledge.attack_actor}的攻击链",
            "所有攻击阶段按预期执行完成",
            "目标系统产生预期告警日志",
        ],
        estimated_duration="2-4小时",
        notes=f"基于{knowledge.attack_actor}公开情报生成的靶场方案",
    )


class BlueprintGenNode:
    """Node: generate a structured range blueprint from knowledge."""

    def __call__(self, state: RangeBuildState) -> Command[Any]:
        if not state.knowledge_data:
            state.final_message = "错误：缺少知识数据，无法生成蓝图。"
            return Command(
                update={"final_message": state.final_message},
                goto="__end__",
            )

        modifications = state.blueprint_modifications
        blueprint = (
            _llm_generate_blueprint(state.knowledge_data, modifications)
            or _rule_based_blueprint(state.knowledge_data)
        )

        return Command(
            update={
                "blueprint": blueprint,
                "blueprint_approved": False,
                "blueprint_modifications": None,
            },
            goto="human_review",
        )
