#!/usr/bin/env python3
"""CLI entry point for the LangGraph-based intelligent range construction system.

Usage:
    python -m src.main "帮我构建一个APT28攻击政府行业的靶场"
    python -m src.main --interactive
"""

import logging
logging.getLogger("langgraph").setLevel(logging.ERROR)
logging.getLogger("langgraph.pregel").setLevel(logging.ERROR)

import argparse
import sys
import uuid

from langgraph.types import Command

from src.graph.graph import build_range_graph
from src.graph.state import RangeBuildState


def run_command(command: str) -> None:
    """Run a single range construction command through the LangGraph workflow."""
    graph = build_range_graph()
    thread_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 50}

    print(f"\n{'='*60}")
    print(f"  网络靶场智能构建系统")
    print(f"{'='*60}")
    print(f"  指令: {command}\n")

    initial_state = RangeBuildState(user_command=command)

    try:
        for event in graph.stream(initial_state, config=config, stream_mode="updates"):
            for node_name, value in event.items():
                if isinstance(value, dict) and "final_message" in value and value["final_message"]:
                    print(f"\n{'='*60}")
                    print(f"  结果")
                    print(f"{'='*60}")
                    print(f"  {value['final_message']}")
                elif isinstance(value, dict):
                    for k, v in value.items():
                        if v is not None and k not in ("query_params", "knowledge_data"):
                            if k == "blueprint":
                                print(f"\n  [蓝图已生成，等待用户审核]")
                            else:
                                print(f"  [{node_name}] {k} = {_summarize(v)}")

        # Handle interrupts: prompt user for review
        snapshots = list(graph.get_state_history(config))
        while snapshots and snapshots[0].next:
            print(f"\n  [需要审核] 蓝图已生成，请审核:")
            print(f"    1. 审核通过")
            print(f"    2. 修改后重新生成")
            print(f"    3. 取消构建")
            choice = input("  请选择 (1/2/3): ").strip()

            if choice == "1":
                resume = Command(resume={"type": "approve"})
            elif choice == "2":
                mods = input("  请输入修改意见: ").strip()
                resume = Command(resume={"type": "modify", "modifications": mods or "请优化"})
            else:
                resume = Command(resume={"type": "cancel"})

            for event in graph.stream(resume, config=config, stream_mode="updates"):
                for node_name, value in event.items():
                    if isinstance(value, dict) and "final_message" in value and value["final_message"]:
                        print(f"\n{'='*60}")
                        print(f"  结果")
                        print(f"{'='*60}")
                        print(f"  {value['final_message']}")

            snapshots = list(graph.get_state_history(config))

        print(f"\n{'='*60}\n")

    except Exception as e:
        print(f"\n  [错误] 执行异常: {e}", file=sys.stderr)
        sys.exit(1)


def _summarize(value: object) -> str:
    """Create a short summary of a value for display."""
    if isinstance(value, str):
        return value if len(value) < 80 else value[:77] + "..."
    if isinstance(value, list):
        return f"[{len(value)} items]"
    if hasattr(value, "model_dump"):
        return f"<{type(value).__name__}>"
    return str(value)[:80]


def interactive_mode() -> None:
    """Run in interactive REPL mode."""
    print("网络靶场智能构建系统 (交互模式)")
    print("输入 'exit' 或 'quit' 退出\n")
    while True:
        try:
            cmd = input(">>> ").strip()
            if not cmd:
                continue
            if cmd.lower() in ("exit", "quit"):
                break
            run_command(cmd)
        except KeyboardInterrupt:
            print("\n退出")
            break
        except EOFError:
            break


def main() -> None:
    parser = argparse.ArgumentParser(
        description="基于 LangGraph 的网络靶场智能构建系统"
    )
    parser.add_argument("command", nargs="?", help="自然语言靶场构建指令")
    parser.add_argument(
        "-i", "--interactive",
        action="store_true",
        help="交互模式",
    )
    args = parser.parse_args()

    if args.interactive or not args.command:
        interactive_mode()
    else:
        run_command(args.command)


if __name__ == "__main__":
    main()
