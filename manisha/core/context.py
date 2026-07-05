"""System context — builds the ambient awareness Manisha uses on startup."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from manisha.skills.calendar import CalendarManager
    from manisha.skills.tasks import TaskManager


def build_morning_brief(user_name: str, tasks: "TaskManager", calendar: "CalendarManager") -> str:
    """Build a startup context summary that Manisha can use for her opening line."""
    now = datetime.now()
    hour = now.hour

    greeting = "Good morning" if hour < 12 else "Good afternoon" if hour < 18 else "Good evening"

    pending_tasks = tasks.get_tasks()
    upcoming_events = calendar.get_upcoming(hours_ahead=8)

    parts = [f"{greeting}, {user_name}."]

    if upcoming_events:
        if len(upcoming_events) == 1:
            e = upcoming_events[0]
            start = datetime.fromisoformat(e["start"])
            parts.append(f"You have one meeting — {e['title']} at {start.strftime('%I:%M %p')}.")
        else:
            parts.append(f"You have {len(upcoming_events)} meetings today.")

    if pending_tasks:
        high = [t for t in pending_tasks if t.get("priority") == "high"]
        if high:
            parts.append(f"{len(high)} high-priority task{'s' if len(high) > 1 else ''} waiting.")
        elif len(pending_tasks) == 1:
            parts.append(f"One task on your list: {pending_tasks[0]['title']}.")
        else:
            parts.append(f"{len(pending_tasks)} tasks on your list.")

    if len(parts) == 1:
        parts.append("Your slate is clear. What would you like to work on?")
    else:
        parts.append("What would you like to start with?")

    return " ".join(parts)
