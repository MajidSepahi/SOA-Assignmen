"""A small Synapse-inspired message pipeline. No Java or XML engine required."""
import asyncio
import json
import re
import sys
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parent

# Logical route -> physical endpoint and tool. The agents cannot name arbitrary tools.
REGISTRY = {
    "calendar.free": ("calendar", "free_slots"),
    "calendar.add": ("calendar", "add_event"),
    "rooms.find": ("rooms", "availability"),
    "rooms.book": ("rooms", "reserve"),
    "rooms.undo": ("rooms", "release"),
}
ENDPOINTS = {"calendar": "calendar_mcp.py", "rooms": "rooms_mcp.py"}


class Fault(Exception):
    """Mediation or endpoint failure."""


@dataclass
class Message:
    request_id: str
    route: str
    body: dict[str, Any]
    destination: tuple[str, str] | None = None


def build(raw: str) -> Message:
    """Message builder: JSON envelope -> mutable message context."""
    try:
        data = json.loads(raw)
        if not isinstance(data, dict) or not isinstance(data["body"], dict):
            raise ValueError
        if not isinstance(data["route"], str) or not isinstance(data["request_id"], str):
            raise ValueError
        return Message(data["request_id"], data["route"], data["body"])
    except (ValueError, KeyError, TypeError) as exc:
        raise Fault("invalid JSON envelope") from exc


def validate(msg: Message) -> None:
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,48}", msg.request_id):
        raise Fault("invalid request id")
    if "request_id" in msg.body:
        raise Fault("duplicate request id")
    if msg.route in ("rooms.find", "rooms.book"):
        size = msg.body.get("group_size")
        if type(size) is not int or not 1 <= size <= 50:
            raise Fault("invalid group size")


def transform(msg: Message) -> None:
    """Translate the common schema into the service-specific schema."""
    if msg.route in ("rooms.find", "rooms.book"):
        msg.body["people"] = msg.body.pop("group_size")
    if msg.route in ("rooms.book", "rooms.undo", "calendar.add"):
        msg.body["request_id"] = msg.request_id


def route(msg: Message) -> None:
    if msg.route not in REGISTRY:
        raise Fault("unknown route")
    msg.destination = REGISTRY[msg.route]


def encode(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False)


class Bus:
    def __init__(self, sessions, trace, timeout=8):
        self.sessions, self.trace, self.timeout = sessions, trace, timeout
        self.sequence = [validate, transform, route]

    async def mediate(self, raw: str) -> str:
        msg = None
        try:
            msg = build(raw)
            for mediator in self.sequence:
                mediator(msg)
            service, tool = msg.destination
            self.trace.append({"to": service, "tool": tool, "arguments": msg.body,
                               "id": msg.request_id})
            result = await asyncio.wait_for(
                self.sessions[service].call_tool(tool, arguments=msg.body), self.timeout
            )
            if result.isError:
                raise Fault(f"{service}.{tool} rejected the request")
            body = result.structuredContent
            if body is None:
                body = json.loads(result.content[0].text)
            if not isinstance(body, dict):
                raise Fault("invalid tool response")
            self.trace.append({"from": service, "result": body, "id": msg.request_id})
            return encode({"request_id": msg.request_id, "body": body})
        except Exception as exc:
            # Fault sequence. A timeout is not proof of failure of a remote write.
            reason = "timeout" if isinstance(exc, TimeoutError) else (
                str(exc) if isinstance(exc, Fault) else type(exc).__name__)
            fault = {"request_id": msg.request_id if msg else None, "fault": reason}
            self.trace.append(fault)
            return encode(fault)

    async def call(self, request_id, name, **body):
        """Proxy used by an agent. The JSON boundary can also be tested directly."""
        raw = encode({"request_id": request_id, "route": name, "body": body})
        reply = json.loads(await self.mediate(raw))
        if "fault" in reply:
            raise Fault(reply["fault"])
        return reply["body"]


@asynccontextmanager
async def connect(trace):
    """Start two processes, negotiate MCP, verify the registry and close in reverse."""
    sessions = {}
    async with AsyncExitStack() as stack:
        for name, script in ENDPOINTS.items():
            params = StdioServerParameters(command=sys.executable,
                                           args=[str(ROOT / "servers" / script)])
            streams = await stack.enter_async_context(stdio_client(params))
            session = await stack.enter_async_context(ClientSession(*streams))
            hello = await asyncio.wait_for(session.initialize(), 20)
            found = {item.name for item in (await session.list_tools()).tools}
            required = {tool for server, tool in REGISTRY.values() if server == name}
            if not required <= found:
                raise Fault(f"missing tools on {name}: {required - found}")
            sessions[name] = session
            trace.append({"mcp": hello.serverInfo.name, "version": hello.protocolVersion,
                          "tools": sorted(found)})
        yield Bus(sessions, trace)
