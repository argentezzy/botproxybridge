from __future__ import annotations

import random
from typing import Any

from telethon.tl import types

from app.api.common import (
    as_bool,
    as_int,
    chat_id,
    markup_to_buttons,
    msg_to_bot_api,
    parse_json_field,
    parse_mode,
    resolve_media_input,
)


async def _send_file(
    client,
    payload: dict[str, Any],
    field: str,
    *,
    upload=None,
    uploads=None,
    file_registry=None,
    token_key: str = "",
    force_document: bool = False,
    voice_note: bool = False,
    video_note: bool = False,
    attributes: list | None = None,
) -> Any:
    entity = chat_id(payload["chat_id"])
    file_obj = await resolve_media_input(
        client,
        payload,
        field,
        upload=upload,
        uploads=uploads,
        file_registry=file_registry,
        token_key=token_key,
    )
    if file_obj is None:
        raise ValueError(f"{field} is required")

    kwargs: dict[str, Any] = {
        "caption": payload.get("caption") or None,
        "force_document": force_document,
        "voice_note": voice_note,
        "video_note": video_note,
        "buttons": markup_to_buttons(payload.get("reply_markup")),
        "silent": as_bool(payload.get("disable_notification")),
        "supports_streaming": as_bool(payload.get("supports_streaming")),
    }
    pm = parse_mode(payload.get("parse_mode"))
    if pm:
        kwargs["parse_mode"] = pm
    reply_to = as_int(payload.get("reply_to_message_id"))
    if reply_to is None and isinstance(payload.get("reply_parameters"), dict):
        reply_to = as_int(payload["reply_parameters"].get("message_id"))
    if reply_to is not None:
        kwargs["reply_to"] = reply_to
    if attributes:
        kwargs["attributes"] = attributes

    msg = await client.send_file(entity, file_obj, **kwargs)
    return msg_to_bot_api(msg, entity)


async def send_photo(client, payload, **ctx):
    return await _send_file(client, payload, "photo", **ctx)


async def send_document(client, payload, **ctx):
    return await _send_file(client, payload, "document", force_document=True, **ctx)


async def send_audio(client, payload, **ctx):
    attrs = []
    duration = as_int(payload.get("duration"))
    title = payload.get("title")
    performer = payload.get("performer")
    if duration or title or performer:
        attrs.append(
            types.DocumentAttributeAudio(
                duration=duration or 0,
                title=str(title) if title else None,
                performer=str(performer) if performer else None,
            )
        )
    return await _send_file(client, payload, "audio", attributes=attrs or None, **ctx)


async def send_voice(client, payload, **ctx):
    return await _send_file(client, payload, "voice", voice_note=True, **ctx)


async def send_video(client, payload, **ctx):
    return await _send_file(client, payload, "video", **ctx)


async def send_animation(client, payload, **ctx):
    return await _send_file(client, payload, "animation", **ctx)


async def send_video_note(client, payload, **ctx):
    return await _send_file(client, payload, "video_note", video_note=True, **ctx)


async def send_sticker(client, payload, **ctx):
    return await _send_file(client, payload, "sticker", **ctx)


async def send_media_group(client, payload, **ctx):
    entity = chat_id(payload["chat_id"])
    media = parse_json_field(payload.get("media")) or []
    if not isinstance(media, list) or len(media) < 1:
        raise ValueError("media must be a non-empty array")

    uploads = ctx.get("uploads") or {}
    files = []
    captions = []
    for item in media:
        if not isinstance(item, dict):
            continue
        mtype = str(item.get("type") or "document")
        media_ref = item.get("media")
        file_obj = None
        if isinstance(media_ref, str) and media_ref.startswith("attach://"):
            name = media_ref[9:]
            if name not in uploads:
                raise ValueError(f"Missing multipart part for {media_ref}")
            from io import BytesIO

            filename, content, _ctype = uploads[name]
            bio = BytesIO(content)
            bio.name = filename
            file_obj = bio
        elif isinstance(media_ref, str) and media_ref.startswith(("http://", "https://")):
            file_obj = media_ref
        elif isinstance(media_ref, str) and media_ref.startswith("lw:") and ctx.get("file_registry"):
            meta = await ctx["file_registry"].ensure_downloaded(
                client, ctx.get("token_key") or "", media_ref
            )
            file_obj = str(ctx["file_registry"].root / meta["file_path"])
        else:
            raise ValueError(f"Unsupported media item for sendMediaGroup: {media_ref!r}")

        files.append(file_obj)
        captions.append(item.get("caption") or "")

    caption = next((c for c in captions if c), None) or None
    reply_to = as_int(payload.get("reply_to_message_id"))
    kwargs: dict[str, Any] = {
        "caption": caption,
        "silent": as_bool(payload.get("disable_notification")),
    }
    if reply_to is not None:
        kwargs["reply_to"] = reply_to
    pm = parse_mode(payload.get("parse_mode"))
    if pm:
        kwargs["parse_mode"] = pm

    result = await client.send_file(entity, files, **kwargs)
    if not isinstance(result, list):
        result = [result]
    return [msg_to_bot_api(m, entity) for m in result if m]


async def send_location(client, payload, **_):
    entity = chat_id(payload["chat_id"])
    geo = types.InputMediaGeoPoint(
        geo_point=types.InputGeoPoint(
            lat=float(payload["latitude"]),
            long=float(payload["longitude"]),
        )
    )
    kwargs: dict[str, Any] = {
        "buttons": markup_to_buttons(payload.get("reply_markup")),
        "silent": as_bool(payload.get("disable_notification")),
    }
    reply_to = as_int(payload.get("reply_to_message_id"))
    if reply_to is not None:
        kwargs["reply_to"] = reply_to
    msg = await client.send_file(entity, geo, **kwargs)
    return msg_to_bot_api(msg, entity)


async def send_venue(client, payload, **_):
    entity = chat_id(payload["chat_id"])
    venue = types.InputMediaVenue(
        geo_point=types.InputGeoPoint(
            lat=float(payload["latitude"]),
            long=float(payload["longitude"]),
        ),
        title=str(payload.get("title") or ""),
        address=str(payload.get("address") or ""),
        provider=str(payload.get("provider") or ""),
        venue_id=str(payload.get("venue_id") or ""),
        venue_type=str(payload.get("venue_type") or ""),
    )
    msg = await client.send_file(
        entity,
        venue,
        buttons=markup_to_buttons(payload.get("reply_markup")),
        silent=as_bool(payload.get("disable_notification")),
    )
    return msg_to_bot_api(msg, entity)


async def send_contact(client, payload, **_):
    entity = chat_id(payload["chat_id"])
    contact = types.InputMediaContact(
        phone_number=str(payload.get("phone_number") or ""),
        first_name=str(payload.get("first_name") or ""),
        last_name=str(payload.get("last_name") or ""),
        vcard=str(payload.get("vcard") or ""),
    )
    msg = await client.send_file(
        entity,
        contact,
        buttons=markup_to_buttons(payload.get("reply_markup")),
        silent=as_bool(payload.get("disable_notification")),
    )
    return msg_to_bot_api(msg, entity)


async def send_dice(client, payload, **_):
    entity = chat_id(payload["chat_id"])
    emoji = str(payload.get("emoji") or "🎲")
    dice = types.InputMediaDice(emoticon=emoji)
    msg = await client.send_file(
        entity,
        dice,
        buttons=markup_to_buttons(payload.get("reply_markup")),
        silent=as_bool(payload.get("disable_notification")),
    )
    return msg_to_bot_api(msg, entity)


def _poll_text(value: str):
    """Telethon layers accept str or TextWithEntities for poll question/answers."""
    try:
        return types.TextWithEntities(text=value, entities=[])
    except Exception:
        return value


async def send_poll(client, payload, **_):
    entity = chat_id(payload["chat_id"])
    question = str(payload.get("question") or "")
    options = parse_json_field(payload.get("options")) or []
    if isinstance(options, list) and options and isinstance(options[0], dict):
        option_texts = [str(o.get("text") or "") for o in options]
    else:
        option_texts = [str(o) for o in options]

    answers = []
    for i, text in enumerate(option_texts):
        try:
            answers.append(types.PollAnswer(text=_poll_text(text), option=bytes([i])))
        except TypeError:
            answers.append(types.PollAnswer(text=text, option=bytes([i])))

    poll_kwargs = dict(
        id=random.randrange(1, 2**63),
        question=_poll_text(question),
        answers=answers,
        public_voters=not as_bool(payload.get("is_anonymous"), default=True),
        multiple_choice=as_bool(payload.get("allows_multiple_answers")),
        quiz=str(payload.get("type") or "regular") == "quiz",
        close_period=as_int(payload.get("open_period")),
        close_date=as_int(payload.get("close_date")),
    )
    try:
        poll = types.Poll(**poll_kwargs)
    except TypeError:
        poll_kwargs["question"] = question
        poll = types.Poll(**{k: v for k, v in poll_kwargs.items() if k != "close_date" or v})

    correct = as_int(payload.get("correct_option_id"))
    solution = payload.get("explanation")
    media = types.InputMediaPoll(
        poll=poll,
        correct_answers=[bytes([correct])] if correct is not None else None,
        solution=str(solution) if solution else None,
    )
    msg = await client.send_file(
        entity,
        media,
        buttons=markup_to_buttons(payload.get("reply_markup")),
        silent=as_bool(payload.get("disable_notification")),
    )
    return msg_to_bot_api(msg, entity)


async def get_file(client, payload, *, file_registry=None, token_key: str = "", **_):
    if not file_registry:
        raise ValueError("file registry missing")
    file_id = str(payload.get("file_id") or "")
    return await file_registry.ensure_downloaded(client, token_key, file_id)


async def stop_poll(client, payload, **_):
    entity = chat_id(payload["chat_id"])
    message_id = int(payload["message_id"])
    msg = await client.get_messages(entity, ids=message_id)
    if not msg or not msg.poll:
        raise ValueError("Poll not found")
    # Close by editing media poll with closed flag
    poll = msg.poll.poll if hasattr(msg.poll, "poll") else msg.poll
    closed = types.Poll(
        id=poll.id,
        question=poll.question,
        answers=poll.answers,
        closed=True,
        public_voters=getattr(poll, "public_voters", None),
        multiple_choice=getattr(poll, "multiple_choice", None),
        quiz=getattr(poll, "quiz", None),
    )
    media = types.InputMediaPoll(poll=closed)
    buttons = markup_to_buttons(payload.get("reply_markup"))
    edited = await client.edit_message(entity, message_id, file=media, buttons=buttons)
    return msg_to_bot_api(edited, entity)
