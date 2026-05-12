"""REST API routes for the range construction web interface."""

import asyncio
import json
import uuid
from typing import Any

from fastapi import APIRouter, HTTPException
from langgraph.types import Command
from pydantic import BaseModel

from src.graph.graph import build_range_graph
from src.graph.state import RangeBuildState
from src.web.event_manager import (
    cleanup,
    create_event_queue,
    get_event_stream,
    push_event,
)

router = APIRouter()


class BuildRequest(BaseModel):
    command: str


class ResumeRequest(BaseModel):
    type: str  # "approve" | "modify" | "cancel"
    modifications: str = ""


# In-memory store for build graph instances and their thread configs
_build_instances: dict[str, dict[str, Any]] = {}


@router.post("/api/build")
async def start_build(req: BuildRequest):
    """Start a new range construction build."""
    if not req.command.strip():
        raise HTTPException(400, "指令不能为空")

    thread_id = str(uuid.uuid4())
    create_event_queue(thread_id)

    graph = build_range_graph()
    config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 50}
    state = RangeBuildState(user_command=req.command)

    _build_instances[thread_id] = {"graph": graph, "config": config, "state": state}

    # Start graph execution in background
    asyncio.create_task(_run_graph(thread_id, graph, state, config))

    return {"thread_id": thread_id}


@router.get("/api/build/{thread_id}/state")
async def get_state(thread_id: str):
    """Get the current state of a build."""
    instance = _build_instances.get(thread_id)
    if not instance:
        raise HTTPException(404, "构建任务不存在或已过期")

    config = instance["config"]
    graph = instance["graph"]
    try:
        snapshots = list(graph.get_state_history(config))
        if snapshots:
            current = snapshots[0]
            return {
                "state": current.values,
                "next": list(current.next) if current.next else [],
            }
    except Exception:
        pass

    return {"state": {}, "next": []}


@router.get("/api/build/{thread_id}/stream")
async def stream_build(thread_id: str):
    """SSE endpoint streaming build progress."""
    return await _sse_response(thread_id)


@router.post("/api/build/{thread_id}/resume")
async def resume_build(thread_id: str, req: ResumeRequest):
    """Resume a build from an interrupt (e.g., blueprint review)."""
    instance = _build_instances.get(thread_id)
    if not instance:
        raise HTTPException(404, "构建任务不存在或已过期")

    config = instance["config"]
    graph = instance["graph"]

    resume_value: dict[str, Any] = {"type": req.type}
    if req.type == "modify":
        resume_value["modifications"] = req.modifications or "请优化蓝图"

    asyncio.create_task(_resume_graph(thread_id, graph, config, resume_value))

    return {"status": "resumed"}


async def _sse_response(thread_id: str):
    """Create SSE streaming response."""
    from sse_starlette.sse import EventSourceResponse

    async def event_generator():
        async for event in get_event_stream(thread_id):
            yield {
                "event": event["event"],
                "data": json.dumps(event["data"], ensure_ascii=False, default=str),
            }

    return EventSourceResponse(event_generator())


async def _run_graph(
    thread_id: str,
    graph: Any,
    state: RangeBuildState,
    config: dict,
) -> None:
    """Run LangGraph workflow in background, pushing events via SSE."""
    try:
        for event in graph.stream(state, config=config, stream_mode="updates"):
            for node_name, value in event.items():
                if isinstance(value, dict):
                    # Check for completion messages
                    if value.get("final_message"):
                        await push_event(thread_id, "complete", {
                            "message": value["final_message"],
                            "node": node_name,
                        })
                        return

                    # Check for blueprint generation
                    if value.get("blueprint") is not None:
                        bp = value["blueprint"]
                        await push_event(thread_id, "awaiting_review", {
                            "blueprint": bp.model_dump() if hasattr(bp, "model_dump") else bp,
                        })
                        continue

                    # Check for compliance issues
                    if value.get("compliance_issues"):
                        await push_event(thread_id, "compliance_issue", {
                            "issues": value["compliance_issues"],
                        })
                        continue

                    # Regular node update
                    update_data = {
                        k: v for k, v in value.items()
                        if v is not None and k not in ("query_params", "knowledge_data")
                    }
                    if update_data:
                        await push_event(thread_id, "node_update", {
                            "node": node_name,
                            "data": _serialize(update_data),
                        })

        # Check for interrupts after stream completes
        await _check_interrupt(thread_id, graph, config)

    except Exception as e:
        await push_event(thread_id, "error", {
            "message": f"构建过程异常: {e}",
        })


async def _check_interrupt(thread_id: str, graph: Any, config: dict) -> None:
    """Check if the graph is paused on an interrupt and notify frontend."""
    try:
        snapshots = list(graph.get_state_history(config))
        if snapshots and snapshots[0].next:
            state = snapshots[0]
            bp = state.values.get("blueprint")
            if bp:
                await push_event(thread_id, "awaiting_review", {
                    "blueprint": bp if isinstance(bp, dict) else str(bp),
                })
            else:
                await push_event(thread_id, "awaiting_review", {
                    "blueprint": None,
                    "next_nodes": list(state.next),
                })
    except Exception:
        pass


async def _resume_graph(
    thread_id: str,
    graph: Any,
    config: dict,
    resume_value: dict,
) -> None:
    """Resume graph execution after an interrupt."""
    try:
        for event in graph.stream(
            Command(resume=resume_value),
            config=config,
            stream_mode="updates",
        ):
            for node_name, value in event.items():
                if isinstance(value, dict):
                    if value.get("final_message"):
                        await push_event(thread_id, "complete", {
                            "message": value["final_message"],
                            "node": node_name,
                        })
                        cleanup(thread_id)
                        return

                    if value.get("blueprint") is not None:
                        bp = value["blueprint"]
                        await push_event(thread_id, "awaiting_review", {
                            "blueprint": bp.model_dump() if hasattr(bp, "model_dump") else bp,
                        })
                        continue

                    if value.get("compliance_issues"):
                        await push_event(thread_id, "compliance_issue", {
                            "issues": value["compliance_issues"],
                        })
                        continue

                    update_data = {
                        k: v for k, v in value.items()
                        if v is not None and k not in ("query_params", "knowledge_data")
                    }
                    if update_data:
                        await push_event(thread_id, "node_update", {
                            "node": node_name,
                            "data": _serialize(update_data),
                        })

        # Check for nested interrupts (compliance -> human_review loop)
        await _check_interrupt(thread_id, graph, config)

    except Exception as e:
        await push_event(thread_id, "error", {
            "message": f"构建恢复异常: {e}",
        })


def _serialize(data: dict) -> dict:
    """Serialize data for JSON response."""
    result = {}
    for k, v in data.items():
        if hasattr(v, "model_dump"):
            result[k] = v.model_dump()
        elif isinstance(v, list):
            result[k] = [
                item.model_dump() if hasattr(item, "model_dump") else str(item)
                for item in v
            ]
        else:
            result[k] = str(v) if not isinstance(v, (str, int, float, bool, type(None))) else v
    return result
