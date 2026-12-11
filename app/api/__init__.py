from __future__ import annotations

import logging
from typing import Any, Awaitable, Callable

from telethon import TelegramClient

from app.api import admin, bots, chat, media, messages
from app.api.stubs import STUB_METHODS, stub_error

logger = logging.getLogger(__name__)

Handler = Callable[..., Awaitable[Any]]

HANDLERS: dict[str, Handler] = {
    # Meta / webhook no-ops
    "getMe": bots.get_me,
    "deleteWebhook": bots.delete_webhook,
    "setWebhook": bots.set_webhook,
    "close": bots.close,
    "logOut": bots.log_out,
    "getWebhookInfo": bots.get_webhook_info,
    "setMyCommands": bots.set_my_commands,
    "getMyCommands": bots.get_my_commands,
    "deleteMyCommands": bots.delete_my_commands,
    "answerCallbackQuery": bots.answer_callback_query,
    "getUserProfilePhotos": bots.get_user_profile_photos,
    # Messages
    "sendMessage": messages.send_message,
    "forwardMessage": messages.forward_message,
    "forwardMessages": messages.forward_messages,
    "copyMessage": messages.copy_message,
    "copyMessages": messages.copy_messages,
    "editMessageText": messages.edit_message_text,
    "editMessageCaption": messages.edit_message_caption,
    "editMessageReplyMarkup": messages.edit_message_reply_markup,
    "deleteMessage": messages.delete_message,
    "deleteMessages": messages.delete_messages,
    "sendChatAction": messages.send_chat_action,
    "pinChatMessage": messages.pin_chat_message,
    "unpinChatMessage": messages.unpin_chat_message,
    "unpinAllChatMessages": messages.unpin_all_chat_messages,
    # Media
    "sendPhoto": media.send_photo,
    "sendDocument": media.send_document,
    "sendAudio": media.send_audio,
    "sendVoice": media.send_voice,
    "sendVideo": media.send_video,
    "sendAnimation": media.send_animation,
    "sendVideoNote": media.send_video_note,
    "sendSticker": media.send_sticker,
    "sendMediaGroup": media.send_media_group,
    "sendLocation": media.send_location,
    "sendVenue": media.send_venue,
    "sendContact": media.send_contact,
    "sendDice": media.send_dice,
    "sendPoll": media.send_poll,
    "stopPoll": media.stop_poll,
    "getFile": media.get_file,
    # Chat
    "getChat": chat.get_chat,
    "getChatMember": chat.get_chat_member,
    "getChatAdministrators": chat.get_chat_administrators,
    "getChatMemberCount": chat.get_chat_member_count,
    "getChatMembersCount": chat.get_chat_member_count,  # legacy alias
    "leaveChat": chat.leave_chat,
    "setChatTitle": chat.set_chat_title,
    "setChatDescription": chat.set_chat_description,
    "setChatPhoto": chat.set_chat_photo,
    "deleteChatPhoto": chat.delete_chat_photo,
    "exportChatInviteLink": chat.export_chat_invite_link,
    "createChatInviteLink": chat.create_chat_invite_link,
    # Admin
    "banChatMember": admin.ban_chat_member,
    "kickChatMember": admin.ban_chat_member,  # legacy
    "unbanChatMember": admin.unban_chat_member,
    "restrictChatMember": admin.restrict_chat_member,
    "promoteChatMember": admin.promote_chat_member,
    "setChatPermissions": admin.set_chat_permissions,
    "setChatAdministratorCustomTitle": admin.set_chat_administrator_custom_title,
    "approveChatJoinRequest": admin.approve_chat_join_request,
    "declineChatJoinRequest": admin.decline_chat_join_request,
}


async def call_bot_api(
    client: TelegramClient,
    method: str,
    payload: dict[str, Any] | None = None,
    *,
    file_registry=None,
    token_key: str = "",
    upload: tuple[str, bytes, str] | None = None,
    uploads: dict[str, tuple[str, bytes, str]] | None = None,
) -> Any:
    payload = dict(payload or {})
    method = str(method or "").strip()

    if method in STUB_METHODS:
        raise ValueError(stub_error(method))

    handler = HANDLERS.get(method)
    if not handler:
        raise ValueError(
            f"Unsupported method: {method}. "
            f"BotProxyBridge covers common Bot API methods for aiogram over MTProto; "
            f"open an issue or add a handler in app/api/."
        )

    return await handler(
        client,
        payload,
        file_registry=file_registry,
        token_key=token_key,
        upload=upload,
        uploads=uploads or {},
    )


def supported_methods() -> list[str]:
    return sorted(HANDLERS.keys())
