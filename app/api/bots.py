from __future__ import annotations

import json
from typing import Any

from telethon.tl.functions.bots import SetBotCommandsRequest
from telethon.tl.functions.messages import SetBotCallbackAnswerRequest
from telethon.tl.functions.users import GetFullUserRequest
from telethon.tl.types import BotCommand, BotCommandScopeDefault

from app.api.common import as_bool, as_int, parse_json_field


async def get_me(client, payload: dict[str, Any] | None = None, **_) -> Any:
    me = await client.get_me()
    # Fields match Bot API / aiogram BotFullInfo (defaults for unsupported MTProto bits).
    return {
        "id": me.id,
        "is_bot": bool(me.bot),
        "first_name": me.first_name or "",
        "username": me.username or "",
        "can_join_groups": True,
        "can_read_all_group_messages": False,
        "supports_guest_queries": False,
        "supports_inline_queries": bool(getattr(me, "bot_inline_placeholder", None) is not None),
        "needs_inline_query_location": False,
        "can_connect_to_business": False,
        "has_main_web_app": False,
        "has_topics_enabled": False,
        "allows_users_to_create_topics": False,
        "has_topic_sidebar": False,
        "can_manage_bots": False,
        "supports_join_request_queries": False,
    }


async def delete_webhook(*_a, **_k) -> Any:
    return True


async def set_webhook(*_a, **_k) -> Any:
    return True


async def close(*_a, **_k) -> Any:
    return True


async def log_out(*_a, **_k) -> Any:
    return True


async def get_webhook_info(*_a, **_k) -> Any:
    return {
        "url": "",
        "has_custom_certificate": False,
        "pending_update_count": 0,
    }


def _parse_commands(raw: Any) -> list[BotCommand]:
    items = parse_json_field(raw) or []
    commands = []
    for item in items:
        if isinstance(item, str):
            item = json.loads(item)
        commands.append(
            BotCommand(
                command=str(item.get("command") or "").lstrip("/"),
                description=str(item.get("description") or "")[:256],
            )
        )
    return commands


async def set_my_commands(client, payload: dict[str, Any], **_) -> Any:
    commands = _parse_commands(payload.get("commands"))
    lang = str(payload.get("language_code") or "")
    await client(
        SetBotCommandsRequest(scope=BotCommandScopeDefault(), lang_code=lang, commands=commands)
    )
    return True


async def delete_my_commands(client, payload: dict[str, Any], **_) -> Any:
    lang = str(payload.get("language_code") or "")
    await client(SetBotCommandsRequest(scope=BotCommandScopeDefault(), lang_code=lang, commands=[]))
    return True


async def get_my_commands(client, payload: dict[str, Any], **_) -> Any:
    me = await client.get_me()
    try:
        full = await client(GetFullUserRequest(me))
        bot_info = getattr(full, "full_user", None)
        commands = getattr(bot_info, "bot_info", None)
        # Telethon structure varies; best-effort
        raw = []
        if commands and getattr(commands, "commands", None):
            raw = commands.commands
        elif hasattr(full, "bot_info") and full.bot_info:
            raw = getattr(full.bot_info, "commands", []) or []
        return [
            {"command": c.command, "description": c.description}
            for c in (raw or [])
        ]
    except Exception:
        return []


async def answer_callback_query(client, payload: dict[str, Any], **_) -> Any:
    await client(
        SetBotCallbackAnswerRequest(
            query_id=int(payload["callback_query_id"]),
            cache_time=int(payload.get("cache_time") or 0),
            message=str(payload.get("text") or "") or None,
            alert=as_bool(payload.get("show_alert")),
            url=str(payload.get("url") or "") or None,
        )
    )
    return True


async def get_user_profile_photos(client, payload: dict[str, Any], **_) -> Any:
    user = await client.get_entity(as_int(payload["user_id"]))
    photos = await client.get_profile_photos(
        user,
        offset=int(payload.get("offset") or 0),
        limit=int(payload.get("limit") or 100),
    )
    result_photos = []
    for ph in photos:
        sizes = []
        for s in getattr(ph, "sizes", []) or []:
            sizes.append(
                {
                    "file_id": f"lw:profile:{user.id}:{getattr(ph, 'id', 0)}:{getattr(s, 'type', 'x')}",
                    "file_unique_id": f"lw:profile:{user.id}:{getattr(ph, 'id', 0)}",
                    "width": int(getattr(s, "w", 0) or 0),
                    "height": int(getattr(s, "h", 0) or 0),
                    "file_size": int(getattr(s, "size", 0) or getattr(s, "bytes", 0) or 0),
                }
            )
        if sizes:
            result_photos.append(sizes)
    return {"total_count": len(result_photos), "photos": result_photos}
