"""Calendar & meeting management — local JSON, extensible to Google Calendar."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from dateutil import parser as dateparser


class CalendarManager:
    def __init__(self, storage_path: Path):
        self.path = storage_path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._events: list[dict] = []
        self._load()

    def get_upcoming(self, hours_ahead: int = 24) -> list[dict]:
        now = datetime.now()
        cutoff = now + timedelta(hours=hours_ahead)
        upcoming = []
        for event in self._events:
            try:
                start = dateparser.parse(event["start"])
                if now <= start <= cutoff:
                    upcoming.append(event)
            except (ValueError, TypeError):
                continue
        return sorted(upcoming, key=lambda e: e["start"])

    def add_event(
        self,
        title: str,
        start: str,
        duration_minutes: int = 60,
        description: str = "",
    ) -> dict:
        try:
            start_dt = dateparser.parse(start)
            end_dt = start_dt + timedelta(minutes=duration_minutes)
        except (ValueError, TypeError):
            raise ValueError(f"Could not parse date: {start!r}")

        event = {
            "id": str(uuid.uuid4())[:8],
            "title": title,
            "start": start_dt.isoformat(),
            "end": end_dt.isoformat(),
            "description": description,
            "created_at": datetime.now().isoformat(),
        }
        self._events.append(event)
        self._save()
        return event

    def summary(self, hours_ahead: int = 24) -> str:
        events = self.get_upcoming(hours_ahead)
        if not events:
            return "No upcoming events."
        lines = []
        for e in events:
            start = dateparser.parse(e["start"])
            lines.append(f"- {e['title']} at {start.strftime('%I:%M %p')}")
        return "\n".join(lines)

    def _save(self) -> None:
        self.path.write_text(json.dumps(self._events, indent=2, ensure_ascii=False))

    def _load(self) -> None:
        if self.path.exists():
            try:
                self._events = json.loads(self.path.read_text())
            except json.JSONDecodeError:
                self._events = []
        else:
            self._events = []
