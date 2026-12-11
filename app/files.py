from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass
class FileRef:
    file_id: str
    chat_id: int
    message_id: int
    kind: str


class FileRegistry:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        self._refs: dict[str, FileRef] = {}

    def register(self, file_id: str, chat_id: int, message_id: int, kind: str) -> None:
        self._refs[file_id] = FileRef(file_id, chat_id, message_id, kind)

    def get(self, file_id: str) -> FileRef | None:
        return self._refs.get(file_id)

    def local_path(self, token_key: str, file_id: str) -> Path:
        safe = file_id.replace(":", "_").replace("/", "_")
        return self.root / token_key / safe

    async def ensure_downloaded(self, client, token_key: str, file_id: str) -> dict[str, Any]:
        path = self.local_path(token_key, file_id)
        path.parent.mkdir(parents=True, exist_ok=True)

        # lw:profile:{user_id}:{photo_id}:{size_type}
        if file_id.startswith("lw:profile:"):
            parts = file_id.split(":")
            if len(parts) < 4:
                raise ValueError("Invalid profile file_id")
            user_id = int(parts[2])
            if not path.exists() or path.stat().st_size == 0:
                # Telethon may append an extension; use returned path.
                saved = await client.download_profile_photo(user_id, file=str(path))
                if not saved:
                    raise ValueError("Profile photo not available")
                saved_path = Path(str(saved))
                if saved_path.resolve() != path.resolve():
                    path.parent.mkdir(parents=True, exist_ok=True)
                    if path.exists():
                        path.unlink()
                    saved_path.replace(path)
            if not path.exists() or path.stat().st_size == 0:
                raise ValueError("Profile photo download failed")
            rel = f"{token_key}/{path.name}"
            return {
                "file_id": file_id,
                "file_unique_id": ":".join(parts[:4]),
                "file_path": rel,
                "file_size": path.stat().st_size,
            }

        ref = self.get(file_id)
        if not ref:
            # lw:{chat_id}:{message_id}:{kind} — rehydrate without in-memory register
            if file_id.startswith("lw:") and not file_id.startswith("lw:profile:"):
                parts = file_id.split(":")
                if len(parts) >= 4:
                    try:
                        chat_id = int(parts[1])
                        message_id = int(parts[2])
                        kind = parts[3]
                        self.register(file_id, chat_id, message_id, kind)
                        ref = self.get(file_id)
                    except ValueError:
                        ref = None
            if not ref:
                raise ValueError("Unknown file_id")
        if not path.exists() or path.stat().st_size == 0:
            msg = await client.get_messages(ref.chat_id, ids=ref.message_id)
            if not msg:
                raise ValueError("Source message not found")
            await client.download_media(msg, file=str(path))
        rel = f"{token_key}/{path.name}"
        return {
            "file_id": file_id,
            "file_unique_id": file_id,
            "file_path": rel,
            "file_size": path.stat().st_size,
        }
