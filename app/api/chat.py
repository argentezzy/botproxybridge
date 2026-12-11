from __future__ import annotations

from typing import Any

from telethon.tl.functions.channels import GetParticipantRequest
from telethon.tl.functions.messages import ExportChatInviteRequest
from telethon.tl.types import (
    ChannelParticipantAdmin,
    ChannelParticipantBanned,
    ChannelParticipantCreator,
    ChannelParticipantSelf,
    ChatParticipantAdmin,
    ChatParticipantCreator,
)

from app.api.common import as_bool, chat_id, normalize_bot_chat_id
from app.converters import user_to_bot_api


def _chat_type(entity) -> str:
    if getattr(entity, "broadcast", False) and not getattr(entity, "megagroup", False):
        return "channel"
    if getattr(entity, "megagroup", False):
        return "supergroup"
    if getattr(entity, "title", None):
        return "group"
    return "private"


def _entity_to_chat(entity, fallback_id: Any = None) -> dict[str, Any]:
    cid = normalize_bot_chat_id(entity) if getattr(entity, "id", None) is not None else fallback_id
    data: dict[str, Any] = {
        "id": cid,
        "type": _chat_type(entity),
        # aiogram ChatFullInfo required fields (Bot API ≥7.x defaults)
        "accent_color_id": 0,
        "max_reaction_count": 0,
        "accepted_gift_types": {
            "unlimited_gifts": False,
            "limited_gifts": False,
            "unique_gifts": False,
            "premium_subscription": False,
            "gifts_from_channels": False,
        },
    }
    title = getattr(entity, "title", None)
    if title:
        data["title"] = title
    username = getattr(entity, "username", None)
    if username:
        data["username"] = username
    first_name = getattr(entity, "first_name", None)
    if first_name:
        data["first_name"] = first_name
    last_name = getattr(entity, "last_name", None)
    if last_name:
        data["last_name"] = last_name
    if getattr(entity, "forum", False):
        data["is_forum"] = True
    return data


def _status_from_participant(participant) -> str:
    if isinstance(participant, (ChannelParticipantCreator, ChatParticipantCreator)):
        return "creator"
    if isinstance(participant, (ChannelParticipantAdmin, ChatParticipantAdmin)):
        return "administrator"
    if isinstance(participant, ChannelParticipantBanned):
        if getattr(participant, "left", False) or getattr(
            getattr(participant, "banned_rights", None), "view_messages", False
        ):
            return "kicked"
        return "restricted"
    if isinstance(participant, ChannelParticipantSelf):
        return "member"
    # ChannelParticipantLeft etc.
    name = type(participant).__name__
    if "Left" in name:
        return "left"
    if "Banned" in name:
        return "kicked"
    return "member"


async def get_chat(client, payload: dict[str, Any], **_) -> Any:
    entity = await client.get_entity(chat_id(payload["chat_id"]))
    return _entity_to_chat(entity, payload["chat_id"])


async def get_chat_member(client, payload: dict[str, Any], **_) -> Any:
    entity = await client.get_entity(chat_id(payload["chat_id"]))
    user = await client.get_entity(chat_id(payload["user_id"]))
    try:
        result = await client(GetParticipantRequest(entity, user))
        participant = result.participant
        status = _status_from_participant(participant)
    except Exception:
        # Fallback for basic groups / missing rights
        status = "member"
        participant = None

    out: dict[str, Any] = {
        "user": user_to_bot_api(user),
        "status": status,
    }
    if participant is not None and getattr(participant, "rank", None):
        out["custom_title"] = participant.rank
    return out


async def get_chat_administrators(client, payload: dict[str, Any], **_) -> Any:
    from telethon.tl.types import ChannelParticipantsAdmins

    entity = chat_id(payload["chat_id"])
    admins = []
    async for user in client.iter_participants(entity, filter=ChannelParticipantsAdmins()):
        participant = getattr(user, "participant", None)
        status = _status_from_participant(participant) if participant else "administrator"
        if status not in ("creator", "administrator"):
            status = "administrator"
        item: dict[str, Any] = {"user": user_to_bot_api(user), "status": status}
        rank = getattr(participant, "rank", None) if participant else None
        if rank:
            item["custom_title"] = rank
        admins.append(item)
    return admins


async def get_chat_member_count(client, payload: dict[str, Any], **_) -> Any:
    entity = await client.get_entity(chat_id(payload["chat_id"]))
    count = getattr(entity, "participants_count", None)
    if count is None:
        try:
            full = await client.get_permissions(entity)
            count = getattr(full, "participant_count", None)
        except Exception:
            count = None
    if count is None:
        # Last resort: iterate (expensive)
        n = 0
        async for _ in client.iter_participants(entity):
            n += 1
            if n >= 10000:
                break
        return n
    return int(count)


async def leave_chat(client, payload: dict[str, Any], **_) -> Any:
    await client.delete_dialog(chat_id(payload["chat_id"]))
    return True


async def set_chat_title(client, payload: dict[str, Any], **_) -> Any:
    entity = chat_id(payload["chat_id"])
    title = str(payload.get("title") or "")
    from telethon.tl.functions.channels import EditTitleRequest
    from telethon.tl.functions.messages import EditChatTitleRequest

    peer = await client.get_entity(entity)
    if getattr(peer, "megagroup", False) or getattr(peer, "broadcast", False):
        await client(EditTitleRequest(channel=peer, title=title))
    else:
        await client(EditChatTitleRequest(chat_id=peer.id, title=title))
    return True


async def set_chat_description(client, payload: dict[str, Any], **_) -> Any:
    entity = await client.get_entity(chat_id(payload["chat_id"]))
    about = str(payload.get("description") or "")
    from telethon.tl.functions.messages import EditChatAboutRequest

    await client(EditChatAboutRequest(peer=entity, about=about))
    return True


async def set_chat_photo(client, payload, **ctx) -> Any:
    from app.api.common import resolve_media_input

    entity = chat_id(payload["chat_id"])
    file_obj = await resolve_media_input(
        client,
        payload,
        "photo",
        upload=ctx.get("upload"),
        uploads=ctx.get("uploads"),
        file_registry=ctx.get("file_registry"),
        token_key=ctx.get("token_key") or "",
    )
    if file_obj is None:
        raise ValueError("photo is required")
    uploaded = await client.upload_file(file_obj)
    from telethon.tl.functions.channels import EditPhotoRequest
    from telethon.tl.functions.messages import EditChatPhotoRequest
    from telethon.tl.types import InputChatUploadedPhoto

    peer = await client.get_entity(entity)
    photo = InputChatUploadedPhoto(file=uploaded)
    if getattr(peer, "megagroup", False) or getattr(peer, "broadcast", False):
        await client(EditPhotoRequest(channel=peer, photo=photo))
    else:
        await client(EditChatPhotoRequest(chat_id=peer.id, photo=photo))
    return True


async def delete_chat_photo(client, payload: dict[str, Any], **_) -> Any:
    from telethon.tl.functions.channels import EditPhotoRequest
    from telethon.tl.functions.messages import EditChatPhotoRequest
    from telethon.tl.types import InputChatPhotoEmpty

    peer = await client.get_entity(chat_id(payload["chat_id"]))
    if getattr(peer, "megagroup", False) or getattr(peer, "broadcast", False):
        await client(EditPhotoRequest(channel=peer, photo=InputChatPhotoEmpty()))
    else:
        await client(EditChatPhotoRequest(chat_id=peer.id, photo=InputChatPhotoEmpty()))
    return True


async def export_chat_invite_link(client, payload: dict[str, Any], **_) -> Any:
    entity = await client.get_input_entity(chat_id(payload["chat_id"]))
    result = await client(ExportChatInviteRequest(peer=entity))
    return getattr(result, "link", None) or str(result)


async def create_chat_invite_link(client, payload: dict[str, Any], **_) -> Any:
    from telethon.tl.functions.messages import ExportChatInviteRequest as Exp

    entity = await client.get_input_entity(chat_id(payload["chat_id"]))
    result = await client(
        Exp(
            peer=entity,
            expire_date=payload.get("expire_date") or None,
            usage_limit=payload.get("member_limit") or None,
            title=payload.get("name") or None,
            request_needed=as_bool(payload.get("creates_join_request")),
        )
    )
    return {
        "invite_link": getattr(result, "link", ""),
        "creator": {},
        "creates_join_request": as_bool(payload.get("creates_join_request")),
        "is_primary": False,
        "is_revoked": False,
    }
