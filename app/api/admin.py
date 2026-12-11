from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from telethon.tl.types import ChatAdminRights, ChatBannedRights

from app.api.common import as_bool, as_int, chat_id, parse_json_field


def _until(payload: dict[str, Any]):
    ts = as_int(payload.get("until_date"))
    if not ts:
        return None
    return datetime.fromtimestamp(ts, tz=timezone.utc)


def _banned_from_permissions(perms: dict[str, Any] | None, until=None) -> ChatBannedRights:
    perms = perms or {}
    # Bot API ChatPermissions: True = allowed. Telethon ChatBannedRights: True = banned.
    def banned(key: str, default_allow: bool = True) -> bool:
        if key not in perms:
            return not default_allow
        return not as_bool(perms.get(key), default=default_allow)

    return ChatBannedRights(
        until_date=until,
        view_messages=False,
        send_messages=banned("can_send_messages"),
        send_media=banned("can_send_media_messages", True),
        send_stickers=banned("can_send_other_messages", True),
        send_gifs=banned("can_send_other_messages", True),
        send_games=banned("can_send_other_messages", True),
        send_inline=banned("can_send_other_messages", True),
        send_polls=banned("can_send_polls", True),
        change_info=banned("can_change_info", False),
        invite_users=banned("can_invite_users", True),
        pin_messages=banned("can_pin_messages", False),
        manage_topics=banned("can_manage_topics", False),
        send_photos=banned("can_send_photos", True),
        send_videos=banned("can_send_videos", True),
        send_roundvideos=banned("can_send_video_notes", True),
        send_audios=banned("can_send_audios", True),
        send_voices=banned("can_send_voice_notes", True),
        send_docs=banned("can_send_documents", True),
        send_plain=banned("can_send_messages"),
    )


def _admin_rights(payload: dict[str, Any]) -> ChatAdminRights:
    return ChatAdminRights(
        change_info=as_bool(payload.get("can_change_info")),
        post_messages=as_bool(payload.get("can_post_messages")),
        edit_messages=as_bool(payload.get("can_edit_messages")),
        delete_messages=as_bool(payload.get("can_delete_messages")),
        ban_users=as_bool(payload.get("can_restrict_members")),
        invite_users=as_bool(payload.get("can_invite_users")),
        pin_messages=as_bool(payload.get("can_pin_messages")),
        add_admins=as_bool(payload.get("can_promote_members")),
        anonymous=as_bool(payload.get("is_anonymous")),
        manage_call=as_bool(payload.get("can_manage_video_chats")),
        other=as_bool(payload.get("can_manage_chat"), default=True),
        manage_topics=as_bool(payload.get("can_manage_topics")),
        post_stories=as_bool(payload.get("can_post_stories")),
        edit_stories=as_bool(payload.get("can_edit_stories")),
        delete_stories=as_bool(payload.get("can_delete_stories")),
    )


async def _resolve_user(client, user_id: Any):
    try:
        return await client.get_input_entity(chat_id(user_id))
    except Exception as exc:
        raise ValueError(
            f"user_id={user_id} is not resolvable by the bot "
            f"(user must be a known member / have interacted). {exc}"
        ) from exc


async def ban_chat_member(client, payload: dict[str, Any], **_) -> Any:
    entity = chat_id(payload["chat_id"])
    user = await _resolve_user(client, payload["user_id"])
    until = _until(payload)
    await client.edit_permissions(
        entity,
        user,
        view_messages=False,
        until_date=until,
    )
    return True


async def unban_chat_member(client, payload: dict[str, Any], **_) -> Any:
    entity = chat_id(payload["chat_id"])
    user = await _resolve_user(client, payload["user_id"])
    # Restoring all permissions
    await client.edit_permissions(entity, user)
    if as_bool(payload.get("only_if_banned"), default=False):
        return True
    return True


async def restrict_chat_member(client, payload: dict[str, Any], **_) -> Any:
    entity = chat_id(payload["chat_id"])
    user = await _resolve_user(client, payload["user_id"])
    perms = parse_json_field(payload.get("permissions")) or {}
    until = _until(payload)
    rights = _banned_from_permissions(perms if isinstance(perms, dict) else {}, until)
    await client.edit_permissions(
        entity,
        user,
        until_date=until,
        send_messages=not rights.send_messages,
        send_media=not rights.send_media,
        send_stickers=not rights.send_stickers,
        send_gifs=not rights.send_gifs,
        send_games=not rights.send_games,
        send_inline=not rights.send_inline,
        send_polls=not rights.send_polls,
        change_info=not rights.change_info,
        invite_users=not rights.invite_users,
        pin_messages=not rights.pin_messages,
    )
    return True


async def promote_chat_member(client, payload: dict[str, Any], **_) -> Any:
    entity = chat_id(payload["chat_id"])
    user = await _resolve_user(client, payload["user_id"])
    rights = _admin_rights(payload)
    await client.edit_admin(
        entity,
        user,
        change_info=rights.change_info,
        post_messages=rights.post_messages,
        edit_messages=rights.edit_messages,
        delete_messages=rights.delete_messages,
        ban_users=rights.ban_users,
        invite_users=rights.invite_users,
        pin_messages=rights.pin_messages,
        add_admins=rights.add_admins,
        manage_call=rights.manage_call,
        anonymous=rights.anonymous,
        title=str(payload.get("custom_title") or "") or None,
    )
    return True


async def set_chat_permissions(client, payload: dict[str, Any], **_) -> Any:
    from telethon.errors import ChatNotModifiedError

    entity = chat_id(payload["chat_id"])
    perms = parse_json_field(payload.get("permissions")) or {}
    if not isinstance(perms, dict):
        raise ValueError("permissions must be an object")
    # Default chat permissions = edit_permissions without user
    try:
        await client.edit_permissions(
            entity,
            send_messages=as_bool(perms.get("can_send_messages"), default=True),
            send_media=as_bool(perms.get("can_send_media_messages"), default=True),
            send_stickers=as_bool(perms.get("can_send_other_messages"), default=True),
            send_gifs=as_bool(perms.get("can_send_other_messages"), default=True),
            send_games=as_bool(perms.get("can_send_other_messages"), default=True),
            send_inline=as_bool(perms.get("can_send_other_messages"), default=True),
            send_polls=as_bool(perms.get("can_send_polls"), default=True),
            change_info=as_bool(perms.get("can_change_info"), default=False),
            invite_users=as_bool(perms.get("can_invite_users"), default=True),
            pin_messages=as_bool(perms.get("can_pin_messages"), default=False),
        )
    except ChatNotModifiedError:
        # Idempotent: already the same permissions — Bot API still returns ok.
        pass
    return True


async def set_chat_administrator_custom_title(client, payload: dict[str, Any], **_) -> Any:
    entity = chat_id(payload["chat_id"])
    user = await _resolve_user(client, payload["user_id"])
    title = str(payload.get("custom_title") or "")
    # Keep existing admin rights, only set title via edit_admin
    await client.edit_admin(entity, user, title=title)
    return True


async def approve_chat_join_request(client, payload: dict[str, Any], **_) -> Any:
    from telethon.tl.functions.messages import HideChatJoinRequestRequest

    entity = await client.get_input_entity(chat_id(payload["chat_id"]))
    user = await client.get_input_entity(chat_id(payload["user_id"]))
    await client(HideChatJoinRequestRequest(peer=entity, user_id=user, approved=True))
    return True


async def decline_chat_join_request(client, payload: dict[str, Any], **_) -> Any:
    from telethon.tl.functions.messages import HideChatJoinRequestRequest

    entity = await client.get_input_entity(chat_id(payload["chat_id"]))
    user = await client.get_input_entity(chat_id(payload["user_id"]))
    await client(HideChatJoinRequestRequest(peer=entity, user_id=user, approved=False))
    return True
