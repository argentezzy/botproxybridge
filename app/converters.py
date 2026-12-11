from __future__ import annotations

from typing import Any


def user_to_bot_api(user) -> dict[str, Any]:
    if not user:
        return {}
    data = {
        "id": int(user.id),
        "is_bot": bool(getattr(user, "bot", False)),
        "first_name": getattr(user, "first_name", None) or "",
    }
    last_name = getattr(user, "last_name", None) or ""
    if last_name:
        data["last_name"] = last_name
    username = getattr(user, "username", None) or ""
    if username:
        data["username"] = username
    if getattr(user, "lang_code", None):
        data["language_code"] = user.lang_code
    return data


def chat_to_bot_api(chat) -> dict[str, Any]:
    if not chat:
        return {}
    chat_id = int(getattr(chat, "id", 0))
    is_channel = getattr(chat, "broadcast", False)
    is_mega = getattr(chat, "megagroup", False)
    if (is_channel or is_mega) and chat_id > 0:
        chat_id = int(f"-100{chat_id}")
    if is_channel and not is_mega:
        chat_type = "channel"
    elif is_mega:
        chat_type = "supergroup"
    elif getattr(chat, "title", None):
        chat_type = "group"
    else:
        chat_type = "private"
    data: dict[str, Any] = {
        "id": chat_id,
        "type": chat_type,
    }
    title = getattr(chat, "title", None) or ""
    if title:
        data["title"] = title
    username = getattr(chat, "username", None) or ""
    if username:
        data["username"] = username
    first_name = getattr(chat, "first_name", None) or ""
    if first_name:
        data["first_name"] = first_name
    last_name = getattr(chat, "last_name", None) or ""
    if last_name:
        data["last_name"] = last_name
    if getattr(chat, "forum", False):
        data["is_forum"] = True
    return data


def _file_id(chat_id: int, message_id: int, kind: str) -> str:
    return f"lw:{chat_id}:{message_id}:{kind}"


def _register_file(file_registry, chat_id: int, message_id: int, kind: str) -> str:
    fid = _file_id(chat_id, message_id, kind)
    if file_registry is not None:
        file_registry.register(fid, chat_id, message_id, kind)
    return fid


async def message_to_bot_api(event, file_registry) -> dict[str, Any]:
    msg = event.message
    chat = await event.get_chat()
    sender = await event.get_sender()
    chat_api = chat_to_bot_api(chat)
    chat_id = int(chat_api["id"])
    data: dict[str, Any] = {
        "message_id": msg.id,
        "date": int(msg.date.timestamp()) if getattr(msg, "date", None) else 0,
        "chat": chat_api,
    }
    if sender:
        data["from"] = user_to_bot_api(sender)

    if getattr(msg, "reply_to", None) and getattr(msg.reply_to, "reply_to_msg_id", None):
        if getattr(msg.reply_to, "forum_topic", False):
            data["message_thread_id"] = msg.reply_to.reply_to_msg_id
        else:
            data["reply_to_message"] = {"message_id": int(msg.reply_to.reply_to_msg_id)}

    text = msg.message or ""

    if msg.voice:
        fid = _register_file(file_registry, chat_id, msg.id, "voice")
        data["voice"] = {
            "file_id": fid,
            "file_unique_id": fid,
            "duration": int(getattr(msg.voice, "duration", 0) or 0),
            "mime_type": getattr(msg.file, "mime_type", None) or "audio/ogg",
            "file_size": int(getattr(msg.file, "size", 0) or 0),
        }
        if text:
            data["caption"] = text
    elif msg.video_note:
        fid = _register_file(file_registry, chat_id, msg.id, "video_note")
        data["video_note"] = {
            "file_id": fid,
            "file_unique_id": fid,
            "length": int(getattr(msg.video_note, "length", 0) or 0),
            "duration": int(getattr(msg.video_note, "duration", 0) or 0),
            "file_size": int(getattr(msg.file, "size", 0) or 0),
        }
    elif msg.audio:
        fid = _register_file(file_registry, chat_id, msg.id, "audio")
        data["audio"] = {
            "file_id": fid,
            "file_unique_id": fid,
            "duration": int(getattr(msg.audio, "duration", 0) or 0),
            "mime_type": getattr(msg.file, "mime_type", None) or "audio/mpeg",
            "file_size": int(getattr(msg.file, "size", 0) or 0),
            "file_name": getattr(msg.file, "name", None) or "audio",
        }
        if text:
            data["caption"] = text
    elif msg.video:
        fid = _register_file(file_registry, chat_id, msg.id, "video")
        data["video"] = {
            "file_id": fid,
            "file_unique_id": fid,
            "width": int(getattr(msg.video, "w", 0) or 0),
            "height": int(getattr(msg.video, "h", 0) or 0),
            "duration": int(getattr(msg.video, "duration", 0) or 0),
            "mime_type": getattr(msg.file, "mime_type", None) or "video/mp4",
            "file_size": int(getattr(msg.file, "size", 0) or 0),
        }
        if text:
            data["caption"] = text
    elif getattr(msg, "gif", None) or (
        msg.document and (getattr(msg.file, "mime_type", "") or "").startswith("image/gif")
    ):
        fid = _register_file(file_registry, chat_id, msg.id, "animation")
        data["animation"] = {
            "file_id": fid,
            "file_unique_id": fid,
            "width": int(getattr(getattr(msg, "document", None), "id", 0) and 0) or 0,
            "height": 0,
            "duration": 0,
            "file_name": getattr(msg.file, "name", None) or "animation.gif",
            "mime_type": getattr(msg.file, "mime_type", None) or "image/gif",
            "file_size": int(getattr(msg.file, "size", 0) or 0),
        }
        if text:
            data["caption"] = text
    elif msg.sticker:
        fid = _register_file(file_registry, chat_id, msg.id, "sticker")
        data["sticker"] = {
            "file_id": fid,
            "file_unique_id": fid,
            "type": "regular",
            "width": int(getattr(msg.sticker, "w", 0) or 0),
            "height": int(getattr(msg.sticker, "h", 0) or 0),
            "is_animated": bool(getattr(msg.sticker, "animated", False)),
            "is_video": bool(getattr(msg.sticker, "video", False)),
            "file_size": int(getattr(msg.file, "size", 0) or 0),
        }
    elif msg.photo:
        fid = _register_file(file_registry, chat_id, msg.id, "photo")
        size = int(getattr(msg.file, "size", 0) or 0)
        data["photo"] = [
            {
                "file_id": fid,
                "file_unique_id": fid,
                "width": int(getattr(msg.photo, "w", 0) or 0),
                "height": int(getattr(msg.photo, "h", 0) or 0),
                "file_size": size,
            }
        ]
        if text:
            data["caption"] = text
    elif msg.contact:
        c = msg.contact
        data["contact"] = {
            "phone_number": getattr(c, "phone_number", "") or "",
            "first_name": getattr(c, "first_name", "") or "",
            "last_name": getattr(c, "last_name", "") or "",
            "user_id": getattr(c, "user_id", None),
        }
    elif msg.geo:
        data["location"] = {
            "latitude": float(getattr(msg.geo, "lat", 0) or 0),
            "longitude": float(getattr(msg.geo, "long", 0) or 0),
        }
    elif msg.poll:
        p = msg.poll
        data["poll"] = {
            "id": str(getattr(p, "id", "")),
            "question": getattr(p, "question", "") or "",
            "options": [
                {"text": getattr(a, "text", "") or "", "voter_count": 0}
                for a in (getattr(p, "answers", None) or [])
            ],
            "total_voter_count": 0,
            "is_closed": bool(getattr(p, "closed", False)),
            "is_anonymous": not bool(getattr(p, "public_voters", False)),
            "type": "quiz" if getattr(p, "quiz", False) else "regular",
            "allows_multiple_answers": bool(getattr(p, "multiple_choice", False)),
        }
    elif msg.dice:
        data["dice"] = {
            "emoji": getattr(msg.dice, "emoticon", "🎲") or "🎲",
            "value": int(getattr(msg.dice, "value", 0) or 0),
        }
    elif msg.document:
        fid = _register_file(file_registry, chat_id, msg.id, "document")
        data["document"] = {
            "file_id": fid,
            "file_unique_id": fid,
            "file_name": getattr(msg.file, "name", None) or "file",
            "mime_type": getattr(msg.file, "mime_type", None) or "application/octet-stream",
            "file_size": int(getattr(msg.file, "size", 0) or 0),
        }
        if text:
            data["caption"] = text
    elif text:
        data["text"] = text

    return data


async def callback_to_bot_api(event) -> dict[str, Any]:
    chat = await event.get_chat()
    sender = await event.get_sender()
    msg = await event.get_message()
    data_raw = event.data.decode("utf-8", errors="replace") if event.data else ""
    result: dict[str, Any] = {
        "id": str(event.query.query_id),
        "from": user_to_bot_api(sender),
        "data": data_raw,
        "chat_instance": str(getattr(event.query, "chat_instance", "") or ""),
    }
    if msg:
        result["message"] = {
            "message_id": msg.id,
            "date": int(msg.date.timestamp()) if getattr(msg, "date", None) else 0,
            "chat": chat_to_bot_api(chat),
            "from": user_to_bot_api(sender),
            "text": msg.message or "",
        }
    return result


async def chat_member_to_bot_api(event) -> dict[str, Any]:
    chat = await event.get_chat()
    user = await event.get_user()
    return {
        "chat": chat_to_bot_api(chat),
        "from": user_to_bot_api(getattr(event, "original_update", None) and None) or user_to_bot_api(user),
        "date": int(getattr(event, "date", None).timestamp()) if getattr(event, "date", None) else 0,
        "old_chat_member": {
            "user": user_to_bot_api(user),
            "status": "member",
        },
        "new_chat_member": {
            "user": user_to_bot_api(user),
            "status": str(getattr(event, "new_participant", None) and "member" or "member"),
        },
    }
