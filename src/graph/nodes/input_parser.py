"""Parse natural language user command into structured query parameters."""

import json
import os
import re
from typing import Any, Optional

from langgraph.types import Command
from typing_extensions import TypedDict

from src.graph.state import RangeBuildState
from src.models.knowledge import QueryParams


def _llm_parse(command: str) -> Optional[QueryParams]:
    """Try to parse using LLM. Returns None if not available."""
    api_key = os.getenv("OPENAI_API_KEY") or os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        return None

    try:
        if os.getenv("OPENAI_API_KEY"):
            from openai import OpenAI
            client = OpenAI()
            resp = client.chat.completions.create(
                model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
                messages=[{
                    "role": "system",
                    "content": "Extract attack_actor, target_industry, attack_type from the user's range-building request. Return JSON with keys: attack_actor, target_industry, attack_type, description.",
                }, {
                    "role": "user",
                    "content": command,
                }],
                temperature=0.1,
                response_format={"type": "json_object"},
            )
            data = json.loads(resp.choices[0].message.content)
            return QueryParams(**data)
    except Exception:
        pass

    try:
        if os.getenv("ANTHROPIC_API_KEY"):
            from anthropic import Anthropic
            client = Anthropic()
            resp = client.messages.create(
                model="claude-sonnet-4-20250506",
                max_tokens=300,
                system="Extract attack_actor, target_industry, attack_type from the user's range-building request. Return valid JSON only with keys: attack_actor, target_industry, attack_type, description.",
                messages=[{"role": "user", "content": command}],
            )
            data = json.loads(resp.content[0].text)
            return QueryParams(**data)
    except Exception:
        pass

    return None


def _rule_based_parse(command: str) -> QueryParams:
    """Fallback rule-based parser for natural language commands."""
    cmd_lower = command.lower()

    # Extract attack actor — case-insensitive regex
    actor_patterns = [
        (re.compile(r"APT\d+", re.IGNORECASE), lambda m: m.group(0).upper()),
        (re.compile(r"lazarus", re.IGNORECASE), lambda _: "Lazarus Group"),
        (re.compile(r"kimsuky", re.IGNORECASE), lambda _: "Kimsuky"),
        (re.compile(r"fancy bear", re.IGNORECASE), lambda _: "APT28"),
        (re.compile(r"cozy bear", re.IGNORECASE), lambda _: "APT29"),
        (re.compile(r"wizard spider", re.IGNORECASE), lambda _: "Wizard Spider"),
    ]
    attack_actor = ""
    for pattern, formatter in actor_patterns:
        m = pattern.search(command)
        if m:
            attack_actor = formatter(m)
            break

    # Extract target industry (Chinese + English keywords)
    industry_keywords = {
        "government": ["政府", "government", "gov"],
        "finance": ["金融", "银行", "finance", "bank"],
        "healthcare": ["医疗", "医院", "healthcare", "hospital"],
        "education": ["教育", "大学", "education", "university"],
        "energy": ["能源", "电力", "energy", "power", "electric"],
        "military": ["军事", "军队", "military", "army"],
        "telecom": ["电信", "通信", "telecom"],
        "media": ["媒体", "media"],
        "manufacturing": ["制造", "manufacturing"],
        "tech": ["科技", "技术", "tech", "technology"],
    }
    target_industry = ""
    for industry, keywords in industry_keywords.items():
        for kw in keywords:
            if kw in cmd_lower:
                target_industry = industry.capitalize()
                break
        if target_industry:
            break

    # Extract attack type
    attack_type = "simulated_attack"
    type_keywords = {
        "phishing": "phishing",
        "ransomware": "ransomware",
        "ddos": "ddos",
        "apt": "apt_attack",
        "penetration": "penetration_test",
    }
    for kw, atype in type_keywords.items():
        if kw in cmd_lower:
            attack_type = atype
            break

    return QueryParams(
        attack_actor=attack_actor or "Unknown_Threat_Actor",
        target_industry=target_industry or "General",
        attack_type=attack_type,
        description=command,
    )


class InputParserNode:
    """Node: parse natural language input → structured QueryParams."""

    def __call__(self, state: RangeBuildState) -> Command[Any]:
        command = state.user_command
        if not command.strip():
            state.final_message = "错误：未提供有效的指令，请输入自然语言描述需要构建的靶场场景。"
            return Command(
                update={"final_message": state.final_message},
                goto="__end__",
            )

        params = _llm_parse(command) or _rule_based_parse(command)
        return Command(
            update={"query_params": params},
            goto="knowledge_query",
        )
