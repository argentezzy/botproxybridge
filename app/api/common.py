from __future__ import annotations

import json
import logging
import re
from io import BytesIO
from typing import Any
from urllib.parse import urlparse

from telethon import Button

logger = logging.getLogger(__name__)


def as_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("1", "true", "yes", "on")


def as_int(value: Any, default: int | None = None) -> int | None:
    if value is None or value == "":
        return default
    return int(value)


def parse_json_field(value: Any) -> Any:
    if isinstance(value, (dict, list)):
        return value
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return value
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return value
    return value


def chat_id(value: Any) -> Any:
    """Telethon bots must use int IDs; digit strings are not phone numbers."""
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, int):
        return value
    text = str(value).strip()
    if re.fullmatch(r"-?\d+", text):
        return int(text)
    return value


def parse_mode(value: Any) -> str | None:
    if not value:
        return None
    mode = str(value).upper()
    if mode == "HTML":
        return "html"
    if mode in ("MARKDOWN", "MARKDOWNV2"):
        return "md"
    return None


def normalize_bot_chat_id(entity) -> int | Any:
    eid = getattr(entity, "id", None)
    if eid is None:
        return eid
    eid = int(eid)
    is_channel = getattr(entity, "broadcast", False) or getattr(entity, "megagroup", False)
    if is_channel and eid > 0:
        return int(f"-100{eid}")
    return eid


def markup_to_buttons(reply_markup: Any):
    reply_markup = parse_json_field(reply_markup)
    if not reply_markup or not isinstance(reply_markup, dict):
        return None

    if reply_markup.get("remove_keyboard"):
        return Button.clear()
    if reply_markup.get("force_reply"):
        force = getattr(Button, "force_reply", None) or getattr(Button, "force", None)
        if force:
            return force()
        from telethon.tl.types import ReplyKeyboardForceReply

        return ReplyKeyboardForceReply(
            single_use=bool(reply_markup.get("selective") is False) or False,
            selective=bool(reply_markup.get("selective")),
        )

    inline_rows = reply_markup.get("inline_keyboard")
    if inline_rows:
        buttons = []
        for row in inline_rows:
            line = []
            for btn in row or []:
                text = str(btn.get("text") or "")
                if btn.get("url"):
                    line.append(Button.url(text, str(btn["url"])))
                elif btn.get("callback_data") is not None:
                    data = str(btn["callback_data"]).encode("utf-8")[:64]
                    line.append(Button.inline(text, data=data))
                elif btn.get("switch_inline_query") is not None:
                    line.append(Button.switch_inline(text, query=str(btn["switch_inline_query"])))
                elif btn.get("switch_inline_query_current_chat") is not None:
                    line.append(
                        Button.switch_inline(
                            text,
                            query=str(btn["switch_inline_query_current_chat"]),
                            same_peer=True,
                        )
                    )
                else:
                    line.append(Button.inline(text, data=b"noop"))
            if line:
                buttons.append(line)
        return buttons or None

    keyboard = reply_markup.get("keyboard")
    if keyboard:
        buttons = []
        for row in keyboard:
            line = []
            for btn in row or []:
                if isinstance(btn, str):
                    line.append(Button.text(btn))
                    continue
                text = str(btn.get("text") or "")
                if btn.get("request_contact"):
                    line.append(Button.request_phone(text))
                elif btn.get("request_location"):
                    line.append(Button.request_location(text))
                elif btn.get("request_poll") is not None:
                    line.append(Button.request_poll(text))
                else:
                    line.append(Button.text(text))
            if line:
                buttons.append(line)
        return buttons or None

    return None


def msg_to_bot_api(msg, chat_id_hint: Any = None) -> dict[str, Any]:
    if msg is None:
        return {}
    entity = getattr(msg, "chat", None)
    resolved_chat = chat_id_hint
    if resolved_chat is None and entity is not None and hasattr(entity, "id"):
        try:
            resolved_chat = normalize_bot_chat_id(entity)
        except Exception:
            resolved_chat = getattr(entity, "id", 0)
    if resolved_chat is None:
        resolved_chat = getattr(msg, "chat_id", 0)

    chat_obj: dict[str, Any] = {"id": chat_id(resolved_chat), "type": "private"}
    if entity is not None and getattr(entity, "title", None):
        chat_obj["title"] = entity.title
        if getattr(entity, "broadcast", False) and not getattr(entity, "megagroup", False):
            chat_obj["type"] = "channel"
        elif getattr(entity, "megagroup", False):
            chat_obj["type"] = "supergroup"
        else:
            chat_obj["type"] = "group"

    data: dict[str, Any] = {
        "message_id": int(msg.id),
        "date": int(msg.date.timestamp()) if getattr(msg, "date", None) else 0,
        "chat": chat_obj,
    }
    text = msg.message or ""
    has_media = bool(getattr(msg, "media", None))
    if text:
        if has_media:
            data["caption"] = text
        else:
            data["text"] = text

    reply_to = getattr(msg, "reply_to", None)
    if reply_to and getattr(reply_to, "reply_to_msg_id", None):
        if getattr(reply_to, "forum_topic", False):
            data["message_thread_id"] = int(reply_to.reply_to_msg_id)
        else:
            data["reply_to_message"] = {"message_id": int(reply_to.reply_to_msg_id)}

    return data


def message_id_result(msg) -> dict[str, Any]:
    return {"message_id": int(msg.id)}


UPLOAD_ALIASES = {
    "photo": ("photo",),
    "document": ("document",),
    "audio": ("audio",),
    "voice": ("voice",),
    "video": ("video",),
    "animation": ("animation",),
    "video_note": ("video_note",),
    "sticker": ("sticker",),
}


async def resolve_media_input(
    client,
    payload: dict[str, Any],
    field: str,
    *,
    upload: tuple[str, bytes, str] | None = None,
    uploads: dict[str, tuple[str, bytes, str]] | None = None,
    file_registry=None,
    token_key: str = "",
):
    """Resolve Bot API media field to something Telethon send_file accepts."""
    uploads = uploads or {}

    if field in uploads:
        filename, content, _ctype = uploads[field]
        bio = BytesIO(content)
        bio.name = filename
        return bio

    if upload and payload.get("_upload_field") == field:
        filename, content, _ctype = upload
        bio = BytesIO(content)
        bio.name = filename
        return bio

    # Single multipart without matching field name (aiogram sometimes uses generic parts)
    if upload and field not in payload and payload.get("_upload_field") in (field, None, ""):
        filename, content, _ctype = upload
        bio = BytesIO(content)
        bio.name = filename
        return bio
    if upload and not payload.get(field) and payload.get("_upload_field") in UPLOAD_ALIASES.get(field, (field,)):
        filename, content, _ctype = upload
        bio = BytesIO(content)
        bio.name = filename
        return bio

    value = payload.get(field)
    if value is None:
        # Last resort: any upload for this send* method
        if upload and not value:
            filename, content, _ctype = upload
            bio = BytesIO(content)
            bio.name = filename
            return bio
        return None
    if isinstance(value, str) and value.startswith("attach://"):
        name = value[9:]
        if name in uploads:
            filename, content, _ctype = uploads[name]
            bio = BytesIO(content)
            bio.name = filename
            return bio
        raise ValueError(f"Missing multipart attach://{name}")

    if isinstance(value, str) and value.startswith(("http://", "https://")):
        return value

    if isinstance(value, str) and value.startswith("lw:") and file_registry:
        meta = await file_registry.ensure_downloaded(client, token_key, value)
        path = file_registry.root / meta["file_path"]
        return str(path)

    if isinstance(value, str) and value:
        if not value.startswith("lw:") and "://" not in value:
            raise ValueError(
                f"file_id from official Bot API is not portable; re-upload the file "
                f"or use a bridge file_id (lw:...). field={field}"
            )
        return value

    return None


def is_url(value: str) -> bool:
    try:
        parsed = urlparse(value)
        return parsed.scheme in ("http", "https") and bool(parsed.netloc)
    except Exception:
        return False


def action_from_chat_action(action: str):
    from telethon.tl import types

    mapping = {
        "typing": types.SendMessageTypingAction(),
        "upload_photo": types.SendMessageUploadPhotoAction(1),
        "record_video": types.SendMessageRecordVideoAction(),
        "upload_video": types.SendMessageUploadVideoAction(1),
        "record_voice": types.SendMessageRecordAudioAction(),
        "upload_voice": types.SendMessageUploadAudioAction(1),
        "upload_document": types.SendMessageUploadDocumentAction(1),
        "find_location": types.SendMessageGeoLocationAction(),
        "record_video_note": types.SendMessageRecordRoundAction(),
        "upload_video_note": types.SendMessageUploadRoundAction(1),
        "choose_sticker": types.SendMessageChooseStickerAction(),
    }
    return mapping.get(str(action or "typing"), types.SendMessageTypingAction())
