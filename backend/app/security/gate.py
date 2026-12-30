"""A waiting line in front of the API.

Every request needs a thread and a database connection. When more requests than connections run at once, the ones that wait hold all the threads, and
the ones that have a connection cannot finish. So only as many requests run together as there are connections for. The others wait here, where waiting
costs nothing, and get a polite "busy" answer if their turn does not come. Slow things have small lines of their own, so they cannot block shopping."""
import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from weakref import WeakKeyDictionary

from starlette.types import Message, Receive

from ..errors import ApiError

RUNNING = 20  # requests at once. Each can need two connections (its own, and one for the security log), and app/db.py allows 40
LINES = {"ai": 5, "upload": 4}
PATIENCE = 15  # seconds in the line
SMALL = 1024 * 1024
_gates: WeakKeyDictionary[asyncio.AbstractEventLoop, dict[str, asyncio.Semaphore]] = WeakKeyDictionary()


def _gate(name: str) -> asyncio.Semaphore:
    gates = _gates.setdefault(asyncio.get_running_loop(), {})
    return gates.setdefault(name, asyncio.Semaphore(LINES.get(name, RUNNING)))


@asynccontextmanager
async def turn(*names: str) -> AsyncIterator[None]:
    held: list[asyncio.Semaphore] = []
    try:
        for name in names:
            gate = _gate(name)
            try:
                await asyncio.wait_for(gate.acquire(), PATIENCE)
            except TimeoutError:
                raise ApiError(503, "busy", "The store is very busy. Please try again in a moment.", headers={"Retry-After": "5"}) from None
            held.append(gate)
        yield
    finally:
        for gate in held:
            gate.release()


async def whole(receive: Receive, seconds: float = 20) -> Receive:
    """Wait for all of a small request before it takes a place in the line, so that someone who sends it one letter at a time holds nobody up."""
    parts: list[Message] = []
    try:
        async with asyncio.timeout(seconds):
            while True:
                parts.append(await receive())
                if parts[-1]["type"] != "http.request" or not parts[-1].get("more_body"):
                    break
    except TimeoutError:
        raise ApiError(408, "too_slow", "The request took too long to arrive. Please try again.") from None
    waiting = iter(parts)

    async def replay() -> Message:
        return next(waiting, None) or await receive()
    return replay
