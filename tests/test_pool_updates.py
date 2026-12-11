from __future__ import annotations

import pytest

from app.pool import BotPool, BotRuntime


@pytest.mark.asyncio
async def test_get_updates_offset_and_filter(tmp_path):
    from app.config import load_settings

    settings = load_settings()
    pool = BotPool(settings)
    runtime = BotRuntime(token="100:TESTTOKEN", token_key="x", client=None, ready=True)
    pool._bots[runtime.token] = runtime

    runtime.updates.append({"update_id": 1, "message": {"text": "a"}})
    runtime.updates.append({"update_id": 2, "callback_query": {"id": "1"}})
    runtime.updates.append({"update_id": 3, "edited_message": {"text": "b"}})
    runtime.update_seq = 3

    only_msg = await pool.get_updates(runtime.token, timeout=0, allowed_updates=["message"])
    assert len(only_msg) == 1
    assert "message" in only_msg[0]

    after = await pool.get_updates(runtime.token, offset=2, timeout=0)
    assert after[0]["update_id"] >= 2

    # Huge offset from real Bot API should reset
    huge = await pool.get_updates(runtime.token, offset=10_000_000, timeout=0)
    assert len(huge) >= 1
