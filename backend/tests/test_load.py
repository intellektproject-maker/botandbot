"""Many requests at once, against a real server. Found by the ZAP scan on 30 December 2026: 40 requests that waited for a database connection used up
every thread, so the 30 requests that had one could not finish, and the store stood still until a restart."""
import asyncio
import collections
import threading
import time

import httpx
import pytest
import uvicorn

from app.main import app


@pytest.fixture
def server(product):
    s = uvicorn.Server(uvicorn.Config(app, port=8765, log_level="error", lifespan="off"))
    t = threading.Thread(target=s.run, daemon=True)
    t.start()
    while not s.started:
        time.sleep(0.02)
    yield "http://127.0.0.1:8765"
    s.should_exit = True
    s.force_exit = True
    t.join(10)


def test_a_rush_of_visitors_does_not_stop_the_store(server):
    async def rush() -> collections.Counter:
        async with httpx.AsyncClient(base_url=server, timeout=40, limits=httpx.Limits(max_connections=300), trust_env=False) as c:
            async def one(n: int) -> int:
                try:
                    return (await c.get(("/api/v1/search", "/api/v1/store", "/api/v1/home", "/api/v1/auth/me")[n % 4], headers={"Cookie": "sid=nobody"})).status_code
                except httpx.HTTPError:
                    return 0
            found = collections.Counter(await asyncio.gather(*(one(n) for n in range(300))))
        # A new connection: the server closes one that was idle for 5 seconds, and that can happen just as a client uses it again.
        async with httpx.AsyncClient(base_url=server, timeout=5, trust_env=False) as c:
            assert (await c.get("/health/ready")).status_code == 200
        return found
    began = time.monotonic()
    found = asyncio.run(rush())
    assert not found[0] and not found[500], found
    assert time.monotonic() - began < 35


def test_the_front_page_answer_is_shared_for_a_moment(shopper, monkeypatch):
    from app.api import shop
    from app.config import config
    calls = []
    monkeypatch.setattr(shop, "_home", lambda db: calls.append(1) or {"n": len(calls)})
    monkeypatch.setattr(config, "environment", "production")
    monkeypatch.setitem(shop._front, "until", 0.0)
    monkeypatch.setitem(shop._front, "page", None)
    assert [shopper.api("GET", "/home")["n"] for _ in range(3)] == [1, 1, 1]


def test_someone_who_sends_slowly_holds_nobody_up():
    from app.errors import ApiError
    from app.security import gate

    async def never() -> dict:
        await asyncio.sleep(60)
        return {}

    async def go() -> str:
        try:
            await gate.whole(never, seconds=0.05)
        except ApiError as e:
            return e.code
        return ""
    assert asyncio.run(go()) == "too_slow"


def test_a_full_line_gets_a_polite_answer(monkeypatch):
    from app.errors import ApiError
    from app.security import gate
    monkeypatch.setattr(gate, "PATIENCE", 0.05)
    monkeypatch.setitem(gate.LINES, "ai", 1)

    async def go() -> int:
        async with gate.turn("ai", "all"):
            try:
                async with gate.turn("ai", "all"):
                    return 0
            except ApiError as e:
                async with gate.turn("all"):  # shopping goes on
                    return e.status
    assert asyncio.run(go()) == 503
