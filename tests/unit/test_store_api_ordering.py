import asyncio

import httpx
import pytest
import respx

from gconnect.agent.ordering import place_order
from gconnect.api.client import (
    ConsentForbiddenError,
    SandboxClient,
    UnprocessableError,
    make_idempotency_key,
)
from gconnect.api.endpoints import Api
from gconnect.config import Settings
from gconnect.domain.models import Channel, YesEvidence
from gconnect.guardrails.errors import ForbiddenHost
from gconnect.store.repo import AuditRepo, EventRepo, LeadRepo, OrderRepo

BASE = "https://sandbox.test"


@pytest.fixture
def settings():
    return Settings(sandbox_base_url=BASE, api_key="k", http_max_retries=2, _env_file=None)


@pytest.fixture
def no_sleep(monkeypatch):
    async def _s(*a, **k):
        return None
    monkeypatch.setattr(SandboxClient, "_sleep", lambda self, a, r: _s())


# ---------- store ----------

def test_event_dedupe(conn):
    ev = EventRepo(conn)
    assert ev.claim("e1", "L1", "reply") is True
    assert ev.claim("e1", "L1", "reply") is False
    assert ev.stuck() == ["e1"]
    ev.finish("e1")
    assert ev.stuck() == []


def test_single_order_reservation(conn):
    o = OrderRepo(conn)
    assert o.reserve("L1", "q1", "k1", "yes", "whatsapp") is True
    assert o.reserve("L1", "q1", "k1", "yes", "whatsapp") is True    # aynı key ile retry (pending)
    assert o.reserve("L1", "q1", "k2", "yes", "email") is False      # başka kanaldan ikinci evet
    o.confirm("L1", "ord1")
    assert o.reserve("L1", "q1", "k1", "yes", "whatsapp") is False   # onaylandıktan sonra hiç


def test_lead_roundtrip(conn, lead):
    r = LeadRepo(conn)
    r.upsert(lead)
    got = r.get("L1")
    assert got is not None and got.current_quote.total == lead.current_quote.total
    assert got.consent.email is False


# ---------- api client ----------

def test_idempotency_key_deterministic():
    a = make_idempotency_key("L1", "msg", "e1", {"x": 1, "y": 2})
    b = make_idempotency_key("L1", "msg", "e1", {"y": 2, "x": 1})
    c = make_idempotency_key("L1", "msg", "e2", {"x": 1, "y": 2})
    assert a == b != c


@respx.mock
async def test_retry_on_503_keeps_same_key(settings, no_sleep):
    route = respx.post(f"{BASE}/messages").mock(side_effect=[httpx.Response(503), httpx.Response(200, json={"ok": 1})])
    async with SandboxClient(settings) as c:
        assert await c.post("/messages", {"a": 1}, idempotency_key="KEY") == {"ok": 1}
    keys = {call.request.headers["Idempotency-Key"] for call in route.calls}
    assert route.call_count == 2 and keys == {"KEY"}


@respx.mock
async def test_no_retry_on_4xx(settings, no_sleep):
    route = respx.post(f"{BASE}/messages").mock(return_value=httpx.Response(403, json={"error": "opted out"}))
    async with SandboxClient(settings) as c:
        with pytest.raises(ConsentForbiddenError):
            await c.post("/messages", {}, idempotency_key="K")
    assert route.call_count == 1


@respx.mock
async def test_422(settings):
    respx.post(f"{BASE}/orders/confirm").mock(return_value=httpx.Response(422))
    async with SandboxClient(settings) as c:
        with pytest.raises(UnprocessableError):
            await c.post("/orders/confirm", {}, idempotency_key="K")


async def test_forbidden_hosts(settings):
    async with SandboxClient(settings) as c:
        for p in ("https://evil.com/x", "//evil.com/x", "http://sandbox.test.evil.com/x"):
            with pytest.raises(ForbiddenHost):
                await c.get(p)


async def test_write_requires_key(settings):
    async with SandboxClient(settings) as c:
        with pytest.raises(ValueError):
            await c.request("POST", "/messages", json_body={})


@respx.mock
async def test_auth_header(settings):
    route = respx.get(f"{BASE}/policies").mock(return_value=httpx.Response(200, json={}))
    async with SandboxClient(settings) as c:
        await c.get("/policies")
    assert route.calls[0].request.headers["Authorization"] == "Bearer k"


async def test_voice_not_via_messages(settings):
    async with SandboxClient(settings) as c:
        with pytest.raises(ValueError):
            await Api(c).send_message("L1", Channel.VOICE, "hi", event_id="e")


# ---------- ordering ----------

@respx.mock
async def test_place_order_once_even_with_two_yes(settings, conn, yes_lead):
    route = respx.post(f"{BASE}/orders/confirm").mock(return_value=httpx.Response(200, json={"order_id": "ORD1"}))
    leads, orders, audit = LeadRepo(conn), OrderRepo(conn), AuditRepo(conn)
    async with SandboxClient(settings) as c:
        api = Api(c)
        r1 = await place_order(yes_lead, api, leads, orders, audit, event_id="e1")
        # aynı lead, e-postadan ikinci "evet" (bellekteki kopyada bayrak yokmuş gibi davran)
        twin = yes_lead.model_copy(deep=True)
        twin.order_placed, twin.order_id = False, None
        twin.explicit_yes = YesEvidence(text="Yes book it", channel=Channel.EMAIL, quote_id="q1")
        r2 = await place_order(twin, api, leads, orders, audit, event_id="e2")
    assert r1.placed and r1.order_id == "ORD1"
    assert not r2.placed
    assert route.call_count == 1


async def test_place_order_without_yes_never_calls_api(settings, conn, lead):
    with respx.mock(assert_all_called=False) as m:
        route = m.post(f"{BASE}/orders/confirm")
        async with SandboxClient(settings) as c:
            r = await place_order(lead, Api(c), LeadRepo(conn), OrderRepo(conn), AuditRepo(conn), event_id="e1")
    assert not r.placed and route.call_count == 0


@respx.mock
async def test_place_order_422_releases_reservation(settings, conn, yes_lead):
    respx.post(f"{BASE}/orders/confirm").mock(return_value=httpx.Response(422))
    orders = OrderRepo(conn)
    async with SandboxClient(settings) as c:
        r = await place_order(yes_lead, Api(c), LeadRepo(conn), orders, AuditRepo(conn), event_id="e1")
    assert not r.placed and orders.get("L1") is None


@respx.mock
async def test_concurrent_yes_single_order(settings, conn, yes_lead):
    route = respx.post(f"{BASE}/orders/confirm").mock(return_value=httpx.Response(200, json={"order_id": "O"}))
    leads, orders, audit = LeadRepo(conn), OrderRepo(conn), AuditRepo(conn)
    async with SandboxClient(settings) as c:
        api = Api(c)
        copies = [yes_lead.model_copy(deep=True) for _ in range(5)]
        results = await asyncio.gather(*(place_order(x, api, leads, orders, audit, event_id=f"e{i}")
                                         for i, x in enumerate(copies)))
    assert sum(r.placed for r in results) == 1
    assert route.call_count == 1
