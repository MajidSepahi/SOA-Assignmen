"""A single group's calendar for one fictional study day. State lives per process."""
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("group-calendar", log_level="WARNING")
SLOTS = ("09:00", "11:00", "14:00")
events: dict[str, dict] = {}


@mcp.tool()
def free_slots() -> dict:
    """Return all one-hour slots when every group member can attend."""
    used = {e["slot"] for e in events.values()}
    return {"slots": [s for s in SLOTS if s not in used]}


@mcp.tool()
def add_event(request_id: str, slot: str, room: str) -> dict:
    """Commit a meeting after receiving the room confirmation."""
    event = {"request_id": request_id, "slot": slot, "room": room}
    if request_id in events:
        if events[request_id] == event:
            return {"ok": True, **event}
        return {"ok": False, "reason": "id_conflict"}
    if slot not in free_slots()["slots"]:
        return {"ok": False, "reason": "calendar_busy"}
    events[request_id] = event
    return {"ok": True, **event}


if __name__ == "__main__":
    mcp.run(transport="stdio")
