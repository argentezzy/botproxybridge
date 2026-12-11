from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from aiohttp.test_utils import TestClient, TestServer


@pytest.fixture
async def api(token):
    from app import main as main_mod

    runtime = SimpleNamespace(
        client=AsyncMock(),
        files=SimpleNamespace(root=main_mod.STATE.settings.data_dir / "files"),
        token_key="abcd",
    )
    runtime.client.get_me = AsyncMock(
        return_value=SimpleNamespace(
            id=100, bot=True, first_name="T", username="tbot", bot_inline_placeholder=None
        )
    )
    # sendMessage path
    from datetime import datetime, timezone

    runtime.client.send_message = AsyncMock(
        return_value=SimpleNamespace(
            id=5,
            message="pong",
            date=datetime.now(timezone.utc),
            media=None,
            chat=SimpleNamespace(id=10, title=None, broadcast=False, megagroup=False),
            reply_to=None,
            chat_id=10,
        )
    )

    main_mod.STATE.pool.get = AsyncMock(return_value=runtime)
    main_mod.STATE.pool.get_updates = AsyncMock(
        return_value=[{"update_id": 1, "message": {"message_id": 1, "text": "hi", "chat": {"id": 10}}}]
    )

    app = main_mod.create_app()
    server = TestServer(app)
    client = TestClient(server)
    await client.start_server()
    yield client, token
    await client.close()


@pytest.mark.asyncio
async def test_health(api):
    client, _token = api
    resp = await client.get("/health")
    assert resp.status == 200
    data = await resp.json()
    assert data["ok"] is True
    assert data["service"] == "botproxybridge"
    assert data["methods"] >= 50


@pytest.mark.asyncio
async def test_unauthorized(api):
    client, _token = api
    resp = await client.get("/botbad:token/getMe")
    assert resp.status == 401
    data = await resp.json()
    assert data["ok"] is False


@pytest.mark.asyncio
async def test_get_me_http(api):
    client, token = api
    resp = await client.get(f"/bot{token}/getMe")
    assert resp.status == 200
    data = await resp.json()
    assert data["ok"] is True
    assert data["result"]["username"] == "tbot"


@pytest.mark.asyncio
async def test_send_message_http(api):
    client, token = api
    resp = await client.post(
        f"/bot{token}/sendMessage",
        json={"chat_id": 10, "text": "pong"},
    )
    assert resp.status == 200
    data = await resp.json()
    assert data["ok"] is True
    assert data["result"]["text"] == "pong" or data["result"]["message_id"] == 5


@pytest.mark.asyncio
async def test_get_updates_http(api):
    client, token = api
    resp = await client.post(
        f"/bot{token}/getUpdates",
        json={"timeout": 0, "allowed_updates": ["message"]},
    )
    assert resp.status == 200
    data = await resp.json()
    assert data["ok"] is True
    assert data["result"][0]["update_id"] == 1


@pytest.mark.asyncio
async def test_stub_method_http(api):
    client, token = api
    resp = await client.post(f"/bot{token}/sendInvoice", json={"chat_id": 1})
    assert resp.status == 400
    data = await resp.json()
    assert data["ok"] is False
    assert "not supported" in data["description"]
