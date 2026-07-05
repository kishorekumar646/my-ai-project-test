"""Task management — local JSON storage."""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional


class TaskManager:
    def __init__(self, storage_path: Path):
        self.path = storage_path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._tasks: list[dict] = []
        self._load()

    def get_tasks(self, include_done: bool = False) -> list[dict]:
        if include_done:
            return list(self._tasks)
        return [t for t in self._tasks if t["status"] != "done"]

    def add_task(self, title: str, priority: str = "normal", due: Optional[str] = None) -> dict:
        task = {
            "id": str(uuid.uuid4())[:8],
            "title": title,
            "priority": priority,
            "status": "todo",
            "due": due,
            "created_at": datetime.now().isoformat(),
        }
        self._tasks.append(task)
        self._save()
        return task

    def complete_task(self, task_id_or_title: str) -> Optional[dict]:
        for task in self._tasks:
            if task["id"] == task_id_or_title or task_id_or_title.lower() in task["title"].lower():
                task["status"] = "done"
                task["completed_at"] = datetime.now().isoformat()
                self._save()
                return task
        return None

    def delete_task(self, task_id_or_title: str) -> bool:
        before = len(self._tasks)
        self._tasks = [
            t for t in self._tasks
            if t["id"] != task_id_or_title and task_id_or_title.lower() not in t["title"].lower()
        ]
        if len(self._tasks) < before:
            self._save()
            return True
        return False

    def summary(self) -> str:
        pending = self.get_tasks()
        if not pending:
            return "No pending tasks."
        lines = [f"- [{t['priority'].upper()}] {t['title']}" + (f" (due {t['due']})" if t.get("due") else "") for t in pending]
        return "\n".join(lines)

    def _save(self) -> None:
        self.path.write_text(json.dumps(self._tasks, indent=2, ensure_ascii=False))

    def _load(self) -> None:
        if self.path.exists():
            try:
                self._tasks = json.loads(self.path.read_text())
            except json.JSONDecodeError:
                self._tasks = []
        else:
            self._tasks = []
