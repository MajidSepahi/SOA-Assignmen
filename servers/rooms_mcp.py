"""Independent, in-memory study room service for the same fictional day."""
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("study-rooms", log_level="WARNING")
# room name -> seats, times. A small room is the only one free at 09:00.
ROOMS = {"Pine": (2, ["09:00"]), "Cedar": (4, ["11:00"]),
         "Maple": (6, ["14:00"]), "Oak": (8, ["11:00", "14:00"])}
bookings: dict[str, dict] = {}


@mcp.tool()
def availability(people: int) -> dict:
    """List rooms with enough seats, removing already reserved room/time pairs."""
    if not 1 <= people <= 50:
        raise ValueError("people must be between 1 and 50")
    occupied = {(b["room"], b["slot"]) for b in bookings.values()}
    return {"options": [
        {"room": room, "seats": seats, "slot": slot}
        for room, (seats, times) in ROOMS.items() if seats >= people
        for slot in times if (room, slot) not in occupied
    ]}


@mcp.tool()
def reserve(request_id: str, slot: str, room: str, people: int) -> dict:
    """Check again on write and make retries with the same arguments idempotent."""
    record = dict(request_id=request_id, slot=slot, room=room, people=people)
    if request_id in bookings:
        if bookings[request_id] == record:
            return {"ok": True, **record}
        return {"ok": False, "reason": "id_conflict"}
    options = availability(people)["options"]
    if not any(o["room"] == room and o["slot"] == slot for o in options):
        return {"ok": False, "reason": "room_unavailable"}
    bookings[request_id] = record
    return {"ok": True, **record}


@mcp.tool()
def release(request_id: str) -> dict:
    """Undo a reservation if the calendar explicitly rejected the event."""
    return {"released": bookings.pop(request_id, None) is not None}


if __name__ == "__main__":
    mcp.run(transport="stdio")
