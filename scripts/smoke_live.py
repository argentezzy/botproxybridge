#!/usr/bin/env python3
"""Live smoke against a running BotProxyBridge.

Usage:
  python scripts/smoke_live.py --base http://127.0.0.1:8096 --token '123:ABC'
  # or:
  BPB_BASE=http://127.0.0.1:8096 BPB_TOKEN='123:ABC' python scripts/smoke_live.py
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request


def call(base: str, token: str, method: str, payload: dict | None = None) -> dict:
    url = f"{base.rstrip('/')}/bot{token}/{method}"
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if payload is not None else "GET")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default=os.getenv("BPB_BASE", "http://127.0.0.1:8096"))
    parser.add_argument("--token", default=os.getenv("BPB_TOKEN", ""))
    parser.add_argument("--chat-id", default=os.getenv("BPB_CHAT_ID", ""))
    args = parser.parse_args()
    if not args.token:
        print("Need --token or BPB_TOKEN", file=sys.stderr)
        return 2

    print("== health ==")
    with urllib.request.urlopen(f"{args.base.rstrip('/')}/health", timeout=10) as resp:
        health = json.loads(resp.read().decode())
    print(json.dumps(health, ensure_ascii=False, indent=2))

    checks = [
        ("getMe", None),
        ("getWebhookInfo", None),
        ("getUpdates", {"timeout": 0, "limit": 1}),
    ]
    failed = 0
    for method, payload in checks:
        print(f"== {method} ==")
        try:
            out = call(args.base, args.token, method, payload)
            print(json.dumps(out, ensure_ascii=False, indent=2)[:1000])
            if not out.get("ok"):
                failed += 1
        except urllib.error.HTTPError as exc:
            body = exc.read().decode(errors="replace")
            print(f"HTTP {exc.code}: {body[:500]}")
            failed += 1
        except Exception as exc:
            print(f"ERROR: {exc}")
            failed += 1

    if args.chat_id:
        print("== sendMessage ==")
        try:
            out = call(
                args.base,
                args.token,
                "sendMessage",
                {"chat_id": int(args.chat_id) if str(args.chat_id).lstrip("-").isdigit() else args.chat_id, "text": "BotProxyBridge smoke ✅"},
            )
            print(json.dumps(out, ensure_ascii=False, indent=2)[:1000])
            if not out.get("ok"):
                failed += 1
        except Exception as exc:
            print(f"ERROR: {exc}")
            failed += 1

        print("== stub sendInvoice (expect fail) ==")
        try:
            out = call(args.base, args.token, "sendInvoice", {"chat_id": args.chat_id})
            print(json.dumps(out, ensure_ascii=False, indent=2)[:500])
            if out.get("ok"):
                failed += 1
        except urllib.error.HTTPError as exc:
            body = exc.read().decode(errors="replace")
            print(f"expected error HTTP {exc.code}: {body[:300]}")
        except Exception as exc:
            print(f"ERROR: {exc}")
            failed += 1

    print(f"\nDONE failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
