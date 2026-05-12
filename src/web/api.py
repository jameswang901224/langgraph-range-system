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
def _push_safe(thread_id: str, event_type: str, data: Any, loop: asyncio.AbstractEventLoop) -> None:
    """Thread-safe wrapper to push SSE event from executor thread."""
    asyncio.run_coroutine_threadsafe(push_event(thread_id, event_type, data), loop)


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


def _run_graph_sync(
    thread_id: str,
    graph: Any,
    state: RangeBuildState,
    config: dict,
    loop: asyncio.AbstractEventLoop,
) -> None:
    """Run LangGraph workflow synchronously in a thread, pushing SSE events."""
    try:
        for event in graph.stream(state, config=config, stream_mode="updates"):
            for node_name, value in event.items():
                if not isinstance(value, dict):
                    continue

                if value.get("final_message"):
                    _push_safe(thread_id, "complete", {
                        "message": value["final_message"],
                        "node": node_name,
                    }, loop)
                    return

                if value.get("blueprint") is not None:
                    bp = value["blueprint"]
                    _push_safe(thread_id, "awaiting_review", {
                        "blueprint": bp.model_dump() if hasattr(bp, "model_dump") else bp,
                    }, loop)
                    continue

                if value.get("compliance_issues"):
                    _push_safe(thread_id, "compliance_issue", {
                        "issues": value["compliance_issues"],
                    }, loop)
                    continue

                # Always push node_update for every executed node (for progress UI)
                update_data = {
                    k: v for k, v in value.items()
                    if v is not None and k not in ("query_params", "knowledge_data")
                }
                _push_safe(thread_id, "node_update", {
                    "node": node_name,
                    "data": _serialize(update_data) if update_data else {},
                }, loop)

        # After stream ends, check if we're paused on an interrupt
        _check_interrupt_sync(thread_id, graph, config, loop)

    except Exception as e:
        _push_safe(thread_id, "error", {"message": f"构建过程异常: {e}"}, loop)


def _resume_graph_sync(
    thread_id: str,
    graph: Any,
    config: dict,
    resume_value: dict,
    loop: asyncio.AbstractEventLoop,
) -> None:
    """Resume graph execution synchronously in a thread."""
    try:
        for event in graph.stream(
            Command(resume=resume_value),
            config=config,
            stream_mode="updates",
        ):
            for node_name, value in event.items():
                if not isinstance(value, dict):
                    continue

                if value.get("final_message"):
                    _push_safe(thread_id, "complete", {
                        "message": value["final_message"],
                        "node": node_name,
                    }, loop)
                    cleanup(thread_id)
                    return

                if value.get("blueprint") is not None:
                    bp = value["blueprint"]
                    _push_safe(thread_id, "awaiting_review", {
                        "blueprint": bp.model_dump() if hasattr(bp, "model_dump") else bp,
                    }, loop)
                    continue

                if value.get("compliance_issues"):
                    _push_safe(thread_id, "compliance_issue", {
                        "issues": value["compliance_issues"],
                    }, loop)
                    continue

                update_data = {
                    k: v for k, v in value.items()
                    if v is not None and k not in ("query_params", "knowledge_data")
                }
                _push_safe(thread_id, "node_update", {
                    "node": node_name,
                    "data": _serialize(update_data) if update_data else {},
                }, loop)

        # Check for nested interrupts
        _check_interrupt_sync(thread_id, graph, config, loop)

    except Exception as e:
        _push_safe(thread_id, "error", {"message": f"构建恢复异常: {e}"}, loop)


def _check_interrupt_sync(thread_id: str, graph: Any, config: dict, loop: asyncio.AbstractEventLoop) -> None:
    """Check if graph is paused on interrupt and notify frontend."""
    try:
        snapshots = list(graph.get_state_history(config))
        if snapshots and snapshots[0].next:
            state = snapshots[0]
            bp = state.values.get("blueprint")
            if bp:
                _push_safe(thread_id, "awaiting_review", {
                    "blueprint": bp if isinstance(bp, dict) else str(bp),
                }, loop)
            else:
                _push_safe(thread_id, "awaiting_review", {
                    "blueprint": None,
                    "next_nodes": list(state.next),
                }, loop)
    except Exception:
        pass


@router.post("/api/build")
async def start_build(req: BuildRequest):
    """Start a new range construction build in background thread."""
    if not req.command.strip():
        raise HTTPException(400, "指令不能为空")

    thread_id = str(uuid.uuid4())
    create_event_queue(thread_id)

    graph = build_range_graph()
    config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 50}
    state = RangeBuildState(user_command=req.command)

    _build_instances[thread_id] = {"graph": graph, "config": config, "state": state}

    # Run synchronous graph stream in thread pool to avoid blocking the event loop
    loop = asyncio.get_event_loop()
    loop.run_in_executor(None, _run_graph_sync, thread_id, graph, state, config, loop)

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

    # Run synchronous resume in thread pool
    loop = asyncio.get_event_loop()
    loop.run_in_executor(None, _resume_graph_sync, thread_id, graph, config, resume_value, loop)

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
