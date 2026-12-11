from __future__ import annotations

from typing import Any

from telethon.tl.functions.messages import SetTypingRequest

from app.api.common import (
    action_from_chat_action,
    as_bool,
    as_int,
    chat_id,
    markup_to_buttons,
    message_id_result,
    msg_to_bot_api,
    parse_mode,
)


async def send_message(client, payload: dict[str, Any], **_) -> Any:
    entity = chat_id(payload["chat_id"])
    text = payload.get("text") or ""
    buttons = markup_to_buttons(payload.get("reply_markup"))
    link_preview = True
    if payload.get("disable_web_page_preview") is not None:
        link_preview = not as_bool(payload.get("disable_web_page_preview"))
    elif isinstance(payload.get("link_preview_options"), dict):
        link_preview = not as_bool(payload["link_preview_options"].get("is_disabled"))

    kwargs: dict[str, Any] = {
        "entity": entity,
        "message": text,
        "link_preview": link_preview,
        "buttons": buttons,
        "silent": as_bool(payload.get("disable_notification")),
    }

    pm = parse_mode(payload.get("parse_mode"))
    if pm:
        kwargs["parse_mode"] = pm
    reply_to = as_int(payload.get("reply_to_message_id"))
    if reply_to is None and isinstance(payload.get("reply_parameters"), dict):
        reply_to = as_int(payload["reply_parameters"].get("message_id"))
    thread = as_int(payload.get("message_thread_id"))
    if reply_to is not None:
        kwargs["reply_to"] = reply_to
    elif thread is not None:
        kwargs["reply_to"] = thread

    msg = await client.send_message(**kwargs)
    return msg_to_bot_api(msg, entity)


async def forward_message(client, payload: dict[str, Any], **_) -> Any:
    entity = chat_id(payload["chat_id"])
    from_chat = chat_id(payload["from_chat_id"])
    message_id = int(payload["message_id"])
    msgs = await client.forward_messages(
        entity,
        message_id,
        from_chat,
        silent=as_bool(payload.get("disable_notification")),
    )
    msg = msgs[0] if isinstance(msgs, list) else msgs
    return msg_to_bot_api(msg, entity)


async def forward_messages(client, payload: dict[str, Any], **_) -> Any:
    from app.api.common import parse_json_field

    entity = chat_id(payload["chat_id"])
    from_chat = chat_id(payload["from_chat_id"])
    ids = parse_json_field(payload.get("message_ids")) or []
    ids = [int(x) for x in ids]
    msgs = await client.forward_messages(
        entity,
        ids,
        from_chat,
        silent=as_bool(payload.get("disable_notification")),
    )
    if not isinstance(msgs, list):
        msgs = [msgs]
    return [message_id_result(m) for m in msgs if m]


async def copy_message(client, payload: dict[str, Any], **_) -> Any:
    entity = chat_id(payload["chat_id"])
    from_chat = chat_id(payload["from_chat_id"])
    message_id = int(payload["message_id"])
    src = await client.get_messages(from_chat, ids=message_id)
    if not src:
        raise ValueError("Message to copy not found")

    caption = payload.get("caption")
    buttons = markup_to_buttons(payload.get("reply_markup"))
    kwargs: dict[str, Any] = {
        "buttons": buttons,
        "silent": as_bool(payload.get("disable_notification")),
    }
    pm = parse_mode(payload.get("parse_mode") or payload.get("caption_parse_mode"))
    if pm:
        kwargs["parse_mode"] = pm
    reply_to = as_int(payload.get("reply_to_message_id"))
    if reply_to is not None:
        kwargs["reply_to"] = reply_to

    # Telethon: send_message with Message instance copies without forward header
    if caption is not None:
        msg = await client.send_message(entity, src, **kwargs)
        if caption != (src.message or ""):
            try:
                msg = await client.edit_message(
                    entity, msg, text=caption, parse_mode=pm, buttons=buttons
                )
            except Exception:
                pass
    else:
        msg = await client.send_message(entity, src, **kwargs)
    return message_id_result(msg)


async def copy_messages(client, payload: dict[str, Any], **_) -> Any:
    from app.api.common import parse_json_field

    entity = chat_id(payload["chat_id"])
    from_chat = chat_id(payload["from_chat_id"])
    ids = [int(x) for x in (parse_json_field(payload.get("message_ids")) or [])]
    out = []
    for mid in ids:
        src = await client.get_messages(from_chat, ids=mid)
        if not src:
            continue
        msg = await client.send_message(
            entity,
            src,
            silent=as_bool(payload.get("disable_notification")),
        )
        out.append(message_id_result(msg))
    return out


async def edit_message_text(client, payload: dict[str, Any], **_) -> Any:
    entity = chat_id(payload["chat_id"])
    message_id = int(payload["message_id"])
    text = payload.get("text") or ""
    buttons = markup_to_buttons(payload.get("reply_markup"))
    kwargs: dict[str, Any] = {
        "entity": entity,
        "message": message_id,
        "text": text,
        "buttons": buttons,
        "link_preview": not as_bool(payload.get("disable_web_page_preview"), default=False),
    }
    pm = parse_mode(payload.get("parse_mode"))
    if pm:
        kwargs["parse_mode"] = pm
    try:
        msg = await client.edit_message(**kwargs)
    except Exception as exc:
        if "not modified" in str(exc).lower() or "MessageNotModified" in type(exc).__name__:
            return {"message_id": message_id, "chat": {"id": entity}, "text": text}
        raise
    return msg_to_bot_api(msg, entity)


async def edit_message_caption(client, payload: dict[str, Any], **_) -> Any:
    entity = chat_id(payload["chat_id"])
    message_id = int(payload["message_id"])
    caption = payload.get("caption") or ""
    buttons = markup_to_buttons(payload.get("reply_markup"))
    kwargs: dict[str, Any] = {
        "entity": entity,
        "message": message_id,
        "text": caption,
        "buttons": buttons,
    }
    pm = parse_mode(payload.get("parse_mode"))
    if pm:
        kwargs["parse_mode"] = pm
    try:
        msg = await client.edit_message(**kwargs)
    except Exception as exc:
        if "not modified" in str(exc).lower() or "MessageNotModified" in type(exc).__name__:
            return {"message_id": message_id, "chat": {"id": entity}, "caption": caption}
        raise
    return msg_to_bot_api(msg, entity)


async def edit_message_reply_markup(client, payload: dict[str, Any], **_) -> Any:
    entity = chat_id(payload["chat_id"])
    message_id = int(payload["message_id"])
    buttons = markup_to_buttons(payload.get("reply_markup"))
    msg = await client.edit_message(entity, message_id, buttons=buttons)
    return msg_to_bot_api(msg, entity)


async def delete_message(client, payload: dict[str, Any], **_) -> Any:
    await client.delete_messages(chat_id(payload["chat_id"]), [int(payload["message_id"])])
    return True


async def delete_messages(client, payload: dict[str, Any], **_) -> Any:
    from app.api.common import parse_json_field

    ids = [int(x) for x in (parse_json_field(payload.get("message_ids")) or [])]
    await client.delete_messages(chat_id(payload["chat_id"]), ids)
    return True


async def send_chat_action(client, payload: dict[str, Any], **_) -> Any:
    entity = await client.get_input_entity(chat_id(payload["chat_id"]))
    action = action_from_chat_action(str(payload.get("action") or "typing"))
    await client(SetTypingRequest(peer=entity, action=action))
    return True


async def pin_chat_message(client, payload: dict[str, Any], **_) -> Any:
    await client.pin_message(
        chat_id(payload["chat_id"]),
        int(payload["message_id"]),
        notify=not as_bool(payload.get("disable_notification"), default=True),
    )
    return True


async def unpin_chat_message(client, payload: dict[str, Any], **_) -> Any:
    mid = as_int(payload.get("message_id"))
    await client.unpin_message(chat_id(payload["chat_id"]), mid)
    return True


async def unpin_all_chat_messages(client, payload: dict[str, Any], **_) -> Any:
    await client.pin_message(chat_id(payload["chat_id"]), None)
    return True
