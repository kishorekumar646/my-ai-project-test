"""Conversation memory — keeps recent history and persists long-term context."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Optional


class Memory:
    def __init__(self, max_turns: int = 20, persist_path: Optional[Path] = None):
        self.max_turns = max_turns
        self.persist_path = persist_path
        self._history: list[dict] = []
        if persist_path:
            persist_path.mkdir(parents=True, exist_ok=True)
            self._load()

    # ── history ──────────────────────────────────────────────────────────────

    def add_user(self, text: str) -> None:
        self._history.append({"role": "user", "content": text})
        self._trim()

    def add_assistant(self, text: str) -> None:
        self._history.append({"role": "assistant", "content": text})
        self._trim()
        if self.persist_path:
            self._save()

    def get_history(self) -> list[dict]:
        return list(self._history)

    def clear(self) -> None:
        self._history = []

    def _trim(self) -> None:
        # keep at most max_turns pairs (2 messages per turn)
        limit = self.max_turns * 2
        if len(self._history) > limit:
            self._history = self._history[-limit:]

    # ── persistence ──────────────────────────────────────────────────────────

    def _save(self) -> None:
        if not self.persist_path:
            return
        snapshot = {
            "updated_at": datetime.now().isoformat(),
            "history": self._history[-20:],  # save last 10 turns
        }
        path = self.persist_path / "session.json"
        path.write_text(json.dumps(snapshot, indent=2, ensure_ascii=False))

    def _load(self) -> None:
        if not self.persist_path:
            return
        path = self.persist_path / "session.json"
        if not path.exists():
            return
        try:
            data = json.loads(path.read_text())
            self._history = data.get("history", [])
        except (json.JSONDecodeError, KeyError):
            self._history = []
