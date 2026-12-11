from __future__ import annotations

from app.api.common import as_bool, chat_id, markup_to_buttons, parse_mode, parse_json_field


def test_chat_id_int_and_digits():
    assert chat_id(-100123) == -100123
    assert chat_id("-100123") == -100123
    assert chat_id("@channel") == "@channel"
    assert chat_id(" 42 ") == 42


def test_parse_mode():
    assert parse_mode("HTML") == "html"
    assert parse_mode("MarkdownV2") == "md"
    assert parse_mode(None) is None


def test_as_bool():
    assert as_bool(True) is True
    assert as_bool("yes") is True
    assert as_bool("0") is False
    assert as_bool(None, default=True) is True


def test_inline_markup():
    buttons = markup_to_buttons(
        {"inline_keyboard": [[{"text": "A", "callback_data": "x"}, {"text": "B", "url": "https://t.me"}]]}
    )
    assert buttons is not None
    assert len(buttons) == 1
    assert len(buttons[0]) == 2


def test_reply_keyboard_and_remove():
    kb = markup_to_buttons({"keyboard": [[{"text": "Hi"}], [{"text": "Phone", "request_contact": True}]]})
    assert kb is not None
    assert len(kb) == 2
    cleared = markup_to_buttons({"remove_keyboard": True})
    assert cleared is not None


def test_parse_json_field():
    assert parse_json_field('{"a":1}') == {"a": 1}
    assert parse_json_field([1, 2]) == [1, 2]
