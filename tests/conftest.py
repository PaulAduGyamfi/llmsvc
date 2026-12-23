import asyncio
from collections.abc import AsyncGenerator, Generator

import httpx
import pytest
import uvicorn

from llmsvc.main import app, get_provider
from llmsvc.provider import FakeProvider


@pytest.fixture
def fake() -> Generator[FakeProvider]:
    provider = FakeProvider()
    app.dependency_overrides[get_provider] = lambda: provider
    yield provider
    app.dependency_overrides.clear()


@pytest.fixture
async def client() -> AsyncGenerator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.fixture
async def live_client() -> AsyncGenerator[httpx.AsyncClient]:
    """A client for a real local server. ASGITransport buffers the whole response."""
    server = uvicorn.Server(uvicorn.Config(app, port=0, lifespan="off", log_config=None))
    task = asyncio.create_task(server.serve())
    async with asyncio.timeout(5):
        while not server.started:  # noqa: ASYNC110
            await asyncio.sleep(0.01)
    port = server.servers[0].sockets[0].getsockname()[1]
    async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}", timeout=5) as c:
        yield c
    server.should_exit = True
    await task
