"""Both unit tests and end-to-end tests with two real stdio MCP sessions."""
import asyncio
import json
import unittest
from unittest.mock import patch

from agents import Policy, negotiate
from bus import Bus, Fault, Message, connect, route, transform, validate


class Pipeline(unittest.IsolatedAsyncioTestCase):
    def test_translation_and_registry(self):
        msg = Message("abc", "rooms.book", {"group_size": 4})
        for mediator in [validate, transform, route]:
            mediator(msg)
        self.assertEqual(msg.body, {"people": 4, "request_id": "abc"})
        self.assertEqual(msg.destination, ("rooms", "reserve"))

    async def test_invalid_envelope_and_unknown_route(self):
        bus = Bus({}, [])
        for raw in ["bad", "[]", '{"body":null}']:
            self.assertEqual(json.loads(await bus.mediate(raw))["fault"], "invalid JSON envelope")
        with self.assertRaisesRegex(Fault, "unknown route"):
            await bus.call("abc", "rooms.other")

    async def test_reject_invalid_size_before_dispatch(self):
        for size in (True, 0, 51, "4"):
            with self.assertRaisesRegex(Fault, "invalid group size"):
                await Bus({}, []).call("abc", "rooms.find", group_size=size)

    async def test_timeout_goes_to_fault(self):
        class Stuck:
            async def call_tool(self, *args, **kwargs):
                await asyncio.sleep(5)
        bus = Bus({"calendar": Stuck()}, [], timeout=0.01)
        with self.assertRaisesRegex(Fault, "timeout"):
            await bus.call("abc", "calendar.free")

    async def test_model_cannot_invent_room(self):
        policy = Policy([], model="fake")
        with patch.object(policy, "_chat", return_value=("Moon", {})):
            with self.assertRaisesRegex(Fault, "outside allowed set"):
                await policy.choose("room", "pick", "room", ["Oak"], "Oak")

    async def test_compensate_explicit_calendar_rejection(self):
        # A concurrent event appears after the initial free-slot query.
        class Race:
            trace = []
            calls = []

            async def call(self, rid, name, **body):
                self.calls.append(name)
                return {"calendar.free": {"slots": ["11:00"]},
                        "rooms.find": {"options": [{"room": "Cedar", "seats": 4,
                                                    "slot": "11:00"}]},
                        "rooms.book": {"ok": True},
                        "calendar.add": {"ok": False, "reason": "calendar_busy"},
                        "rooms.undo": {"released": True}}[name]
        fake = Race()
        res = await negotiate(fake, "race", 4, "earliest", Policy(fake.trace))
        self.assertEqual(res["status"], "rolled_back")
        self.assertEqual(fake.calls[-2:], ["calendar.add", "rooms.undo"])


class Integration(unittest.IsolatedAsyncioTestCase):
    async def test_two_servers_and_counterproposal(self):
        trace = []
        async with connect(trace) as bus:
            result = await negotiate(bus, "demo", 4, "earliest", Policy(trace))
            self.assertEqual(result, {"status": "confirmed", "id": "demo", "slot": "11:00",
                                      "room": "Cedar", "people": 4})
            self.assertEqual([x["message"]["kind"] for x in trace if "message" in x],
                             ["proposal", "counter", "proposal", "booked", "confirmed"])
            self.assertNotIn("11:00", (await bus.call("test", "calendar.free"))["slots"])
            free = await bus.call("test", "rooms.find", group_size=4)
            self.assertNotIn("Cedar", [o["room"] for o in free["options"]])

    async def test_no_capacity_no_writes(self):
        trace = []
        async with connect(trace) as bus:
            result = await negotiate(bus, "full", 9, "earliest", Policy(trace))
            self.assertEqual(result["status"], "unavailable")
            self.assertFalse(any(x.get("tool") in ("reserve", "add_event") for x in trace))

    async def test_retries_conflicts_and_release(self):
        async with connect([]) as bus:
            args = dict(room="Cedar", slot="11:00", group_size=4)
            call = bus.call
            self.assertFalse((await call("a", "rooms.book", **{**args, "group_size": 5}))["ok"])
            first = await call("a", "rooms.book", **args)
            self.assertTrue(first["ok"])
            self.assertEqual(await call("a", "rooms.book", **args), first)
            self.assertFalse((await call("b", "rooms.book", **args))["ok"])
            changed = await call("a", "rooms.book", **{**args, "room": "Oak"})
            self.assertEqual(changed["reason"], "id_conflict")
            self.assertTrue((await call("a", "rooms.undo"))["released"])
            self.assertTrue((await call("b", "rooms.book", **args))["ok"])


if __name__ == "__main__":
    unittest.main()
