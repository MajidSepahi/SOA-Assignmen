"""Two role-specific agents. Only validated choices can reach the MCP tools."""
import asyncio
import json
import re
from urllib.request import Request, urlopen

from bus import Fault


class Policy:
    """A real chat model or an explicit offline baseline. Never switch silently."""
    def __init__(self, trace, model=None, base="http://127.0.0.1:8088/v1"):
        self.trace, self.model, self.base = trace, model, base.rstrip("/")

    def _chat(self, role, task):
        if self.base not in ("http://127.0.0.1:8088/v1", "http://127.0.0.1:11434/v1"):
            raise Fault("only a local model endpoint is supported")
        data = {"model": self.model, "temperature": 0, "max_tokens": 80,
                "messages": [
                    {"role": "system", "content": role + " Output only the chosen value. /no_think"},
                    {"role": "user", "content": task}]}
        req = Request(self.base + "/chat/completions", data=json.dumps(data).encode(),
                      headers={"Content-Type": "application/json"})
        with urlopen(req, timeout=90) as response:
            result = json.load(response)
        raw = result["choices"][0]["message"]["content"]
        answer = re.sub(r"<think>.*?</think>", "", raw, flags=re.S).strip().strip("\"`' ")
        return answer, result.get("usage", {})

    async def choose(self, agent, role, task, allowed, baseline):
        if not allowed:
            raise Fault("empty choice set")
        if self.model:
            value, usage = await asyncio.to_thread(self._chat, role, task)
        else:
            value, usage = baseline, {}
        self.trace.append({"agent": agent, "policy": self.model or "rules",
                           "task": task, "answer": value, "usage": usage})
        if value not in allowed:
            raise Fault(f"{agent}: choice outside allowed set: {value!r}")
        return value


class CalendarAgent:
    def __init__(self, bus, policy, preference):
        self.bus, self.policy, self.preference = bus, policy, preference

    async def propose(self, rid, size, reply=None):
        slots = (await self.bus.call(rid, "calendar.free"))["slots"]
        if reply:
            slots = [t for t in slots if t in reply["alternatives"]]
        if not slots:
            return {"kind": "stop", "reason": "no_common_slot"}
        slots.sort(reverse=self.preference == "latest")
        choice = await self.policy.choose(
            "calendar", "You coordinate study times for a group.",
            f"Choose the {self.preference} time from {', '.join(slots)}. Reply HH:MM only.",
            slots, slots[0])
        return {"kind": "proposal", "slot": choice, "size": size}

    async def confirm(self, rid, booking):
        return await self.bus.call(rid, "calendar.add", slot=booking["slot"],
                                   room=booking["room"])


class RoomAgent:
    def __init__(self, bus, policy):
        self.bus, self.policy = bus, policy

    async def answer(self, rid, proposal):
        slot, size = proposal["slot"], proposal["size"]
        options = (await self.bus.call(rid, "rooms.find", group_size=size))["options"]
        possible = [o for o in options if o["slot"] == slot]
        if not possible:
            return {"kind": "counter", "alternatives": sorted({o["slot"] for o in options})}
        menu = ", ".join(f"{o['room']} ({o['seats']} seats)" for o in possible)
        room = await self.policy.choose(
            "rooms", "You are a study room allocator. Avoid wasting seats.",
            f"For {size} people at {slot}, choose the smallest suitable room: {menu}. "
            "Reply with the room name only.",
            [o["room"] for o in possible], min(possible, key=lambda x: x["seats"])["room"])
        record = await self.bus.call(rid, "rooms.book", group_size=size, slot=slot, room=room)
        if not record["ok"]:
            return {"kind": "stop", "reason": record["reason"]}
        return {"kind": "booked", "room": room, "slot": slot}

    async def undo(self, rid):
        return await self.bus.call(rid, "rooms.undo")


async def negotiate(bus, rid, size, preference, policy):
    """Bounded conversation. No invented rooms or blind retries of a write."""
    if type(size) is not int or not 1 <= size <= 50:
        raise Fault("invalid group size")
    calendar = CalendarAgent(bus, policy, preference)
    rooms = RoomAgent(bus, policy)

    def send(sender, receiver, message):
        bus.trace.append({"id": rid, "from": sender, "to": receiver, "message": message})

    reply = None
    for _ in range(3):
        proposal = await calendar.propose(rid, size, reply)
        send("calendar", "rooms", proposal)
        if proposal["kind"] == "stop":
            return {"status": "unavailable", "reason": proposal["reason"]}
        reply = await rooms.answer(rid, proposal)
        send("rooms", "calendar", reply)
        if reply["kind"] == "counter":
            continue
        if reply["kind"] == "stop":
            return {"status": "rejected", "reason": reply["reason"]}
        event = await calendar.confirm(rid, reply)
        if event["ok"]:
            send("calendar", "rooms", {"kind": "confirmed", "slot": event["slot"]})
            return {"status": "confirmed", "id": rid, "slot": event["slot"],
                    "room": event["room"], "people": size}
        send("calendar", "rooms", {"kind": "cancel", "reason": event["reason"]})
        undone = await rooms.undo(rid)
        return {"status": "rolled_back" if undone["released"] else "check_required",
                "reason": event["reason"]}
    return {"status": "unavailable", "reason": "round_limit"}
