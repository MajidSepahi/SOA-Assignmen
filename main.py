"""Run from the project directory with Python 3.11+."""
import argparse
import asyncio
import json
from pathlib import Path
import sys
import uuid

from agents import Policy, negotiate
from bus import connect


async def run(args):
    trace = []
    rid = args.id or uuid.uuid4().hex[:12]
    base = f"http://127.0.0.1:{args.port}/v1"
    policy = Policy(trace, args.model, base)
    try:
        async with connect(trace) as bus:
            result = await negotiate(bus, rid, args.people, args.preference, policy)
    except Exception as exc:
        while isinstance(exc, ExceptionGroup) and len(exc.exceptions) == 1:
            exc = exc.exceptions[0]
        result = {"status": "error", "id": rid, "reason": str(exc),
                  "hint": "Check the trace and model endpoint before retrying."}
    for item in trace:
        if "message" in item:
            print(item["from"], "->", item["to"], json.dumps(item["message"]))
    print(json.dumps(result))
    if args.trace:
        args.trace.write_text(json.dumps({"mode": args.model or "rules", "trace": trace,
                                          "result": result}, indent=2) + "\n", encoding="utf-8")
    return 1 if result["status"] in ("error", "check_required") else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="One-day group study booking")
    parser.add_argument("--people", type=int, default=4)
    parser.add_argument("--preference", choices=["earliest", "latest"], default="earliest")
    parser.add_argument("--id", help="Optional correlation ID")
    parser.add_argument("--trace", type=Path, help="Write full JSON trace")
    parser.add_argument("--model", help="Local model name. Omit for a rules-only run.")
    parser.add_argument("--port", choices=[8088, 11434], type=int, default=8088)
    sys.exit(asyncio.run(run(parser.parse_args())))
