"""SSE event manager for real-time build status updates."""

import asyncio
from typing import Any

_build_events: dict[str, asyncio.Queue] = {}


def create_event_queue(thread_id: str) -> asyncio.Queue:
    """Create a new event queue for a build session."""
    queue: asyncio.Queue = asyncio.Queue()
    _build_events[thread_id] = queue
    return queue


async def push_event(thread_id: str, event_type: str, data: Any) -> None:
    """Push an event to the build's event queue."""
    queue = _build_events.get(thread_id)
    if queue is None:
        return
    await queue.put({"event": event_type, "data": data})


async def get_event_stream(thread_id: str):
    """Generator that yields events from the build's queue."""
    queue = _build_events.get(thread_id)
    if queue is None:
        yield {"event": "not_found", "data": {"message": "构建任务不存在或已过期，请返回首页重新开始。"}}
        return

    try:
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=30.0)
                yield event
                if event["event"] in ("complete", "error"):
                    break
            except asyncio.TimeoutError:
                # Send keepalive ping
                yield {"event": "ping", "data": {}}
    except asyncio.CancelledError:
        pass
    finally:
        _build_events.pop(thread_id, None)


def cleanup(thread_id: str) -> None:
    """Clean up event queue for a build."""
    _build_events.pop(thread_id, None)
