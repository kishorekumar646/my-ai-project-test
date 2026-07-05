"""The AI brain — Ollama (local, free, no API key needed)."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

import ollama

from manisha.config import AppConfig
from manisha.core.memory import Memory
from manisha.personality.profiles import get_system_prompt
from manisha.skills.code_review import get_git_diff, read_file_for_review
from manisha.skills.tasks import TaskManager
from manisha.vision.screen import capture_screen

ACTION_PATTERN = re.compile(r"<action>(.*?)</action>", re.IGNORECASE | re.DOTALL)


class Brain:
    def __init__(self, config: AppConfig, memory: Memory, tasks: TaskManager, calendar: Any):
        self.config = config
        self.memory = memory
        self.tasks = tasks
        self.calendar = calendar
        self._base_system = get_system_prompt(
            user_name=config.user.name,
            assistant_name=config.manisha.name,
            personality=config.personality.profile,
            language=config.personality.language,
            response_style=config.personality.response_style,
        )

    def think(self, user_message: str) -> str:
        """Process a user message and return Manisha's response."""
        extra = self._gather_extra_context(user_message)
        full_message = f"{user_message}\n\n{extra}" if extra else user_message

        self.memory.add_user(full_message)

        messages = [{"role": "system", "content": self._build_system_with_context()}]
        messages += self.memory.get_history()

        response = ollama.chat(
            model=self.config.ai.model,
            messages=messages,
            options={
                "temperature": self.config.ai.temperature,
                "num_predict": self.config.ai.max_tokens,
            },
        )

        raw_text = response["message"]["content"].strip()
        clean_text = self._execute_actions(raw_text)
        self.memory.add_assistant(clean_text)
        return clean_text

    # ── context builder ───────────────────────────────────────────────────────

    def _build_system_with_context(self) -> str:
        now = datetime.now()
        pending = self.tasks.get_tasks()
        upcoming = self.calendar.get_upcoming(hours_ahead=12)

        task_lines = "\n".join(
            f"  - [{t['priority'].upper()}] {t['title']}" for t in pending
        ) or "  (none)"

        event_lines = "\n".join(
            f"  - {e['title']} at {datetime.fromisoformat(e['start']).strftime('%I:%M %p')}"
            for e in upcoming
        ) or "  (none)"

        return self._base_system + f"""
--- LIVE CONTEXT (refreshed each message) ---
Current time : {now.strftime("%I:%M %p, %A %B %d %Y")}
Pending tasks:
{task_lines}
Upcoming events (next 12h):
{event_lines}
----------------------------------------------

You can silently take actions by embedding them in your response:
  <action>add_task: title | priority</action>          priority = low/normal/high
  <action>complete_task: title fragment</action>
  <action>add_event: title | YYYY-MM-DD HH:MM | duration_minutes</action>

Strip all <action> tags before the final reply — never show them to the user.
"""

    # ── extra context ─────────────────────────────────────────────────────────

    def _gather_extra_context(self, message: str) -> str:
        msg_lower = message.lower()
        parts: list[str] = []

        path_match = re.search(r"[\w./~\\-]+\.\w{1,6}", message)
        if path_match and any(k in msg_lower for k in ("review", "read", "check", "look at", "open")):
            result = read_file_for_review(path_match.group())
            if "content" in result:
                parts.append(
                    f"[File: {result['path']} — {result['lines']} lines]\n"
                    f"```{result['language']}\n{result['content']}\n```"
                )
            elif "error" in result:
                parts.append(f"[Could not read file: {result['error']}]")

        if any(k in msg_lower for k in ("git diff", "my changes", "what changed")):
            diff = get_git_diff(".")
            if diff:
                parts.append(f"[Git diff]\n```diff\n{diff[:3000]}\n```")

        if any(k in msg_lower for k in ("my screen", "what's on screen", "what do you see")):
            data = capture_screen(self.config.screen.monitor_index)
            if data:
                parts.append("[Screen captured.]")

        return "\n\n".join(parts)

    # ── action parser ─────────────────────────────────────────────────────────

    def _execute_actions(self, text: str) -> str:
        actions = ACTION_PATTERN.findall(text)
        clean = ACTION_PATTERN.sub("", text).strip()

        for action in actions:
            action = action.strip()
            try:
                if action.startswith("add_task:"):
                    parts = [p.strip() for p in action[len("add_task:"):].split("|")]
                    self.tasks.add_task(title=parts[0], priority=parts[1] if len(parts) > 1 else "normal")
                elif action.startswith("complete_task:"):
                    self.tasks.complete_task(action[len("complete_task:"):].strip())
                elif action.startswith("add_event:"):
                    parts = [p.strip() for p in action[len("add_event:"):].split("|")]
                    if len(parts) >= 2:
                        self.calendar.add_event(
                            title=parts[0],
                            start=parts[1],
                            duration_minutes=int(parts[2]) if len(parts) > 2 else 60,
                        )
            except Exception:
                pass

        return clean
