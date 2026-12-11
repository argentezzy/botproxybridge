from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture(scope="session", autouse=True)
def _test_env(tmp_path_factory):
    data = tmp_path_factory.mktemp("bpb-data")
    os.environ["TELEGRAM_API_ID"] = "12345"
    os.environ["TELEGRAM_API_HASH"] = "0123456789abcdef0123456789abcdef"
    os.environ["MTPROXY_SECRET"] = "00" * 16
    os.environ["ALLOWED_BOT_TOKENS"] = "100:TESTTOKEN"
    os.environ["DATA_DIR"] = str(data)
    os.environ["LISTEN_HOST"] = "127.0.0.1"
    os.environ["LISTEN_PORT"] = "18096"
    yield


@pytest.fixture
def token() -> str:
    return "100:TESTTOKEN"
