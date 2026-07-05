"""The AI brain — Claude API with tool use, prompt caching, and full context."""

from __future__ import annotations

import base64
import json
from datetime import datetime
from typing import Any, Optional

import anthropic

from manisha.config import AppConfig
from manisha.core.memory import Memory
from manisha.personality.profiles import get_system_prompt
from manisha.skills.calendar import CalendarManager
from manisha.skills.code_review import get_git_diff, read_file_for_review
from manisha.skills.tasks import TaskManager
from manisha.vision.screen import capture_screen


TOOLS: list[dict] = [
    {
        "name": "get_time",
        "description": "Get the current time, date, and day of the week.",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "read_screen",
        "description": "Capture and analyze what is currently visible on the user's screen.",
        "input_schema": {
            "type": "object",
            "properties": {
                "question": {
                    "type": "string",
                    "description": "What to look for or analyze in the screenshot.",
                }
            },
            "required": ["question"],
        },
    },
    {
        "name": "read_file",
        "description": "Read a file from disk. Use for code review or reading any text file.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Absolute or relative path to the file."}
            },
            "required": ["path"],
        },
    },
    {
        "name": "get_git_diff",
        "description": "Get the current git diff to review recent code changes.",
        "input_schema": {
            "type": "object",
            "properties": {
                "repo_path": {"type": "string", "description": "Path to the git repository."}
            },
            "required": [],
        },
    },
    {
        "name": "get_tasks",
        "description": "Get the current task list.",
        "input_schema": {
            "type": "object",
            "properties": {
                "include_done": {"type": "boolean", "default": False}
            },
            "required": [],
        },
    },
    {
        "name": "add_task",
        "description": "Add a new task to the task list.",
        "input_schema": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "priority": {"type": "string", "enum": ["low", "normal", "high"], "default": "normal"},
                "due": {"type": "string", "description": "Optional due date/time string."},
            },
            "required": ["title"],
        },
    },
    {
        "name": "complete_task",
        "description": "Mark a task as done by its ID or title fragment.",
        "input_schema": {
            "type": "object",
            "properties": {
                "task_id_or_title": {"type": "string"}
            },
            "required": ["task_id_or_title"],
        },
    },
    {
        "name": "get_calendar",
        "description": "Get upcoming meetings and events.",
        "input_schema": {
            "type": "object",
            "properties": {
                "hours_ahead": {"type": "integer", "default": 24}
            },
            "required": [],
        },
    },
    {
        "name": "add_event",
        "description": "Add a new calendar event.",
        "input_schema": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "start": {"type": "string", "description": "Date/time string, e.g. '2024-01-15 10:00 AM'"},
                "duration_minutes": {"type": "integer", "default": 60},
                "description": {"type": "string"},
            },
            "required": ["title", "start"],
        },
    },
]


class Brain:
    def __init__(self, config: AppConfig, memory: Memory, tasks: TaskManager, calendar: CalendarManager):
        self.config = config
        self.memory = memory
        self.tasks = tasks
        self.calendar = calendar
        self.client = anthropic.Anthropic(api_key=config.anthropic_api_key)
        self._system_prompt = get_system_prompt(
            user_name=config.user.name,
            assistant_name=config.manisha.name,
            personality=config.personality.profile,
            language=config.personality.language,
            response_style=config.personality.response_style,
        )

    def think(self, user_message: str, screen_data: Optional[dict] = None) -> str:
        """Process a user message and return Manisha's response."""
        self.memory.add_user(user_message)

        if screen_data:
            content = [
                {"type": "image", "source": {"type": "base64", "media_type": screen_data["media_type"], "data": screen_data["base64"]}},
                {"type": "text", "text": user_message},
            ]
        else:
            content = user_message

        messages = self.memory.get_history()[:-1]  # all except last (we'll add content version)
        messages.append({"role": "user", "content": content})

        response_text = self._call_claude(messages)
        self.memory.add_assistant(response_text)
        return response_text

    def _call_claude(self, messages: list[dict]) -> str:
        response = self.client.messages.create(
            model=self.config.ai.model,
            max_tokens=self.config.ai.max_tokens,
            system=[
                {
                    "type": "text",
                    "text": self._system_prompt,
                    "cache_control": {"type": "ephemeral"},  # prompt caching
                }
            ],
            tools=TOOLS,
            messages=messages,
        )

        # Handle tool use in a loop
        while response.stop_reason == "tool_use":
            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    result = self._execute_tool(block.name, block.input)
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": json.dumps(result, ensure_ascii=False),
                    })

            messages = messages + [
                {"role": "assistant", "content": response.content},
                {"role": "user", "content": tool_results},
            ]

            response = self.client.messages.create(
                model=self.config.ai.model,
                max_tokens=self.config.ai.max_tokens,
                system=[
                    {
                        "type": "text",
                        "text": self._system_prompt,
                        "cache_control": {"type": "ephemeral"},
                    }
                ],
                tools=TOOLS,
                messages=messages,
            )

        return self._extract_text(response)

    def _execute_tool(self, name: str, inputs: dict) -> Any:
        try:
            if name == "get_time":
                now = datetime.now()
                return {
                    "time": now.strftime("%I:%M %p"),
                    "date": now.strftime("%A, %B %d %Y"),
                    "iso": now.isoformat(),
                }

            elif name == "read_screen":
                data = capture_screen(self.config.screen.monitor_index)
                if data is None:
                    return {"error": "Screen capture not available. Install mss and Pillow."}
                return {
                    "captured": True,
                    "width": data["width"],
                    "height": data["height"],
                    "note": "Screenshot captured. Analyzing...",
                    "_screen_data": data,
                }

            elif name == "read_file":
                return read_file_for_review(inputs.get("path", ""))

            elif name == "get_git_diff":
                diff = get_git_diff(inputs.get("repo_path", "."))
                return {"diff": diff} if diff else {"diff": None, "note": "No changes found"}

            elif name == "get_tasks":
                tasks = self.tasks.get_tasks(include_done=inputs.get("include_done", False))
                return {"tasks": tasks, "count": len(tasks)}

            elif name == "add_task":
                task = self.tasks.add_task(
                    title=inputs["title"],
                    priority=inputs.get("priority", "normal"),
                    due=inputs.get("due"),
                )
                return {"added": True, "task": task}

            elif name == "complete_task":
                task = self.tasks.complete_task(inputs["task_id_or_title"])
                return {"completed": task is not None, "task": task}

            elif name == "get_calendar":
                events = self.calendar.get_upcoming(inputs.get("hours_ahead", 24))
                return {"events": events, "count": len(events)}

            elif name == "add_event":
                event = self.calendar.add_event(
                    title=inputs["title"],
                    start=inputs["start"],
                    duration_minutes=inputs.get("duration_minutes", 60),
                    description=inputs.get("description", ""),
                )
                return {"added": True, "event": event}

            else:
                return {"error": f"Unknown tool: {name}"}

        except Exception as e:
            return {"error": str(e)}

    @staticmethod
    def _extract_text(response) -> str:
        parts = []
        for block in response.content:
            if hasattr(block, "text"):
                parts.append(block.text)
        return " ".join(parts).strip() or "I'm sorry, I didn't get a response. Please try again."
