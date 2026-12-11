from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.api import HANDLERS, STUB_METHODS, call_bot_api, supported_methods


def _msg(mid: int = 7, text: str = "hi", chat_id: int = 10):
    return SimpleNamespace(
        id=mid,
        message=text,
        date=datetime.now(timezone.utc),
        media=None,
        chat=SimpleNamespace(id=chat_id, title=None, broadcast=False, megagroup=False),
        reply_to=None,
        chat_id=chat_id,
    )


@pytest.fixture
def client():
    c = AsyncMock()
    c.send_message = AsyncMock(return_value=_msg())
    c.edit_message = AsyncMock(return_value=_msg(text="edited"))
    c.delete_messages = AsyncMock(return_value=True)
    c.forward_messages = AsyncMock(return_value=_msg(mid=9))
    c.send_file = AsyncMock(return_value=_msg(mid=11))
    c.get_me = AsyncMock(
        return_value=SimpleNamespace(id=100, bot=True, first_name="T", username="tbot", bot_inline_placeholder=None)
    )
    c.get_entity = AsyncMock(
        return_value=SimpleNamespace(
            id=10, title="Chat", username="c", broadcast=False, megagroup=True, first_name=None
        )
    )
    c.get_input_entity = AsyncMock(return_value=MagicMock())
    c.pin_message = AsyncMock()
    c.unpin_message = AsyncMock()
    c.edit_permissions = AsyncMock()
    c.edit_admin = AsyncMock()
    c.delete_dialog = AsyncMock()
    c.get_messages = AsyncMock(return_value=_msg(mid=3, text="src"))
    c.__call__ = AsyncMock(return_value=True)
    return c


@pytest.mark.asyncio
async def test_get_me(client):
    result = await call_bot_api(client, "getMe", {})
    assert result["is_bot"] is True
    assert result["id"] == 100
    assert result["username"] == "tbot"


@pytest.mark.asyncio
async def test_send_message(client):
    result = await call_bot_api(
        client,
        "sendMessage",
        {
            "chat_id": "10",
            "text": "hello",
            "parse_mode": "HTML",
            "reply_markup": {"inline_keyboard": [[{"text": "ok", "callback_data": "1"}]]},
        },
    )
    client.send_message.assert_awaited()
    assert result["message_id"] == 7
    assert result["chat"]["id"] == 10


@pytest.mark.asyncio
async def test_edit_and_delete(client):
    edited = await call_bot_api(
        client, "editMessageText", {"chat_id": 10, "message_id": 7, "text": "edited"}
    )
    assert edited["message_id"] == 7
    deleted = await call_bot_api(client, "deleteMessage", {"chat_id": 10, "message_id": 7})
    assert deleted is True


@pytest.mark.asyncio
async def test_forward_copy(client):
    fwd = await call_bot_api(
        client, "forwardMessage", {"chat_id": 10, "from_chat_id": 11, "message_id": 3}
    )
    assert fwd["message_id"] == 9
    copied = await call_bot_api(
        client, "copyMessage", {"chat_id": 10, "from_chat_id": 11, "message_id": 3}
    )
    assert "message_id" in copied


@pytest.mark.asyncio
async def test_send_photo_multipart(client):
    result = await call_bot_api(
        client,
        "sendPhoto",
        {"chat_id": 10, "caption": "pic", "_upload_field": "photo"},
        upload=("a.jpg", b"\xff\xd8\xff", "image/jpeg"),
        uploads={"photo": ("a.jpg", b"\xff\xd8\xff", "image/jpeg")},
    )
    client.send_file.assert_awaited()
    assert result["message_id"] == 11


@pytest.mark.asyncio
async def test_send_document_url(client):
    result = await call_bot_api(
        client,
        "sendDocument",
        {"chat_id": 10, "document": "https://example.com/a.pdf"},
    )
    client.send_file.assert_awaited()
    assert result["message_id"] == 11


@pytest.mark.asyncio
async def test_get_chat(client):
    result = await call_bot_api(client, "getChat", {"chat_id": -10010})
    assert result["type"] == "supergroup"
    assert "title" in result


@pytest.mark.asyncio
async def test_ban_and_webhook_stubs(client):
    assert await call_bot_api(client, "banChatMember", {"chat_id": 10, "user_id": 1}) is True
    assert await call_bot_api(client, "deleteWebhook", {}) is True
    info = await call_bot_api(client, "getWebhookInfo", {})
    assert info["url"] == ""


@pytest.mark.asyncio
async def test_unsupported_and_stub_methods(client):
    with pytest.raises(ValueError, match="Unsupported method"):
        await call_bot_api(client, "totallyFakeMethod", {})
    with pytest.raises(ValueError, match="not supported"):
        await call_bot_api(client, "sendInvoice", {"chat_id": 1})


def test_registry_coverage():
    methods = supported_methods()
    assert "sendMessage" in methods
    assert "getMe" in methods
    assert len(methods) >= 50
    assert "sendInvoice" in STUB_METHODS
    # every registered handler is callable
    for name, handler in HANDLERS.items():
        assert callable(handler), name
