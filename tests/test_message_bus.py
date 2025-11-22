from __future__ import annotations

from services.events.message_bus import MessageBus


def test_message_bus_publish_subscribe():
    bus = MessageBus()
    calls = []

    def handler(msg):
        calls.append((msg.topic, msg.payload.get("x")))
        return msg.payload.get("x")

    bus.subscribe("alpha", handler)
    res = bus.publish("alpha", {"x": 42})
    assert calls == [("alpha", 42)]
    assert res and res[0] == 42


def test_message_bus_ask_returns_first_non_none():
    bus = MessageBus()

    def h1(msg):
        return None

    def h2(msg):
        return {"ok": True, "v": msg.payload.get("v", 0) + 1}

    bus.subscribe("beta", h1)
    bus.subscribe("beta", h2)

    out = bus.ask("beta", {"v": 7})
    assert out == {"ok": True, "v": 8}

