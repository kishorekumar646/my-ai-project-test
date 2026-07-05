"""Microsoft Teams / Outlook calendar via Microsoft Graph API.

Auth flow:
  - First run: opens device-code login in browser (one time only)
  - After that: uses cached refresh token silently
  - Token cache stored at ~/.manisha/teams_token_cache.json
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import msal
import requests

GRAPH_BASE = "https://graph.microsoft.com/v1.0"
SCOPES = ["Calendars.Read", "Calendars.ReadWrite", "User.Read"]
TOKEN_CACHE_FILE = Path.home() / ".manisha" / "teams_token_cache.json"


class TeamsCalendarManager:
    """Microsoft Teams / Outlook calendar — same interface as CalendarManager."""

    def __init__(self, client_id: str, tenant_id: str = "common"):
        self.client_id = client_id
        self.tenant_id = tenant_id
        self._token: Optional[str] = None
        self._cache = self._load_cache()
        self._app = msal.PublicClientApplication(
            client_id=client_id,
            authority=f"https://login.microsoftonline.com/{tenant_id}",
            token_cache=self._cache,
        )

    # ── public interface (matches CalendarManager) ────────────────────────────

    def get_upcoming(self, hours_ahead: int = 24) -> list[dict]:
        """Return upcoming events as normalized dicts."""
        token = self._get_token()
        if not token:
            return []

        now = datetime.now(timezone.utc)
        end = now + timedelta(hours=hours_ahead)

        params = {
            "startDateTime": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "endDateTime": end.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "$orderby": "start/dateTime",
            "$select": "subject,start,end,location,onlineMeeting,bodyPreview",
            "$top": 20,
        }

        resp = requests.get(
            f"{GRAPH_BASE}/me/calendarView",
            headers=self._headers(token),
            params=params,
            timeout=10,
        )
        resp.raise_for_status()
        raw_events = resp.json().get("value", [])
        return [self._normalize(e) for e in raw_events]

    def add_event(
        self,
        title: str,
        start: str,
        duration_minutes: int = 60,
        description: str = "",
    ) -> dict:
        """Create a new event in the user's default calendar."""
        token = self._get_token()
        if not token:
            raise RuntimeError("Not authenticated with Microsoft. Run authenticate() first.")

        from dateutil import parser as dateparser
        start_dt = dateparser.parse(start)
        if start_dt.tzinfo is None:
            start_dt = start_dt.astimezone()
        end_dt = start_dt + timedelta(minutes=duration_minutes)

        body = {
            "subject": title,
            "body": {"contentType": "text", "content": description},
            "start": {
                "dateTime": start_dt.strftime("%Y-%m-%dT%H:%M:%S"),
                "timeZone": "Asia/Kolkata",
            },
            "end": {
                "dateTime": end_dt.strftime("%Y-%m-%dT%H:%M:%S"),
                "timeZone": "Asia/Kolkata",
            },
        }

        resp = requests.post(
            f"{GRAPH_BASE}/me/events",
            headers={**self._headers(token), "Content-Type": "application/json"},
            json=body,
            timeout=10,
        )
        resp.raise_for_status()
        return self._normalize(resp.json())

    def summary(self, hours_ahead: int = 24) -> str:
        """Human-readable summary of upcoming events."""
        try:
            events = self.get_upcoming(hours_ahead)
        except Exception as e:
            return f"Could not fetch Teams calendar: {e}"

        if not events:
            return "No upcoming meetings in Teams."

        lines = []
        for e in events:
            start = datetime.fromisoformat(e["start"])
            location = f" | {e['location']}" if e.get("location") else ""
            teams_link = " [Teams link available]" if e.get("is_online") else ""
            lines.append(f"- {e['title']} at {start.strftime('%I:%M %p')}{location}{teams_link}")
        return "\n".join(lines)

    # ── authentication ────────────────────────────────────────────────────────

    def authenticate(self) -> bool:
        """
        Run the device-code auth flow. Prints a URL + code for the user to visit.
        Only needed once — token is cached after first login.
        """
        flow = self._app.initiate_device_flow(scopes=SCOPES)
        if "user_code" not in flow:
            print(f"[Teams Auth] Failed to create device flow: {flow.get('error_description')}")
            return False

        print("\n" + "="*60)
        print("  Microsoft Teams Login Required")
        print("="*60)
        print(f"\n  {flow['message']}\n")
        print("  1. Open the URL above in your browser")
        print(f"  2. Enter code: {flow['user_code']}")
        print("  3. Sign in with your Microsoft / Infosys account")
        print("="*60 + "\n")

        result = self._app.acquire_token_by_device_flow(flow)
        if "access_token" in result:
            self._token = result["access_token"]
            self._save_cache()
            print("[Teams Auth] Authenticated successfully! Token cached.")
            return True

        print(f"[Teams Auth] Authentication failed: {result.get('error_description')}")
        return False

    def is_authenticated(self) -> bool:
        return self._get_token(silent_only=True) is not None

    # ── internals ─────────────────────────────────────────────────────────────

    def _get_token(self, silent_only: bool = False) -> Optional[str]:
        accounts = self._app.get_accounts()
        if accounts:
            result = self._app.acquire_token_silent(SCOPES, account=accounts[0])
            if result and "access_token" in result:
                self._save_cache()
                return result["access_token"]

        if silent_only:
            return None

        # Cached token expired or missing — need re-auth
        self.authenticate()
        accounts = self._app.get_accounts()
        if accounts:
            result = self._app.acquire_token_silent(SCOPES, account=accounts[0])
            if result and "access_token" in result:
                return result["access_token"]

        return None

    def _headers(self, token: str) -> dict:
        return {"Authorization": f"Bearer {token}", "Accept": "application/json"}

    def _normalize(self, event: dict) -> dict:
        """Convert Graph API event format to our internal format."""
        start_raw = event.get("start", {}).get("dateTime", "")
        end_raw = event.get("end", {}).get("dateTime", "")

        try:
            start_dt = datetime.fromisoformat(start_raw.replace("Z", "+00:00"))
            end_dt = datetime.fromisoformat(end_raw.replace("Z", "+00:00"))
            # Convert to local time
            start_local = start_dt.astimezone().replace(tzinfo=None)
            end_local = end_dt.astimezone().replace(tzinfo=None)
        except (ValueError, AttributeError):
            start_local = datetime.now()
            end_local = datetime.now()

        location = event.get("location", {}).get("displayName", "")
        online = event.get("onlineMeeting") is not None

        return {
            "id": event.get("id", ""),
            "title": event.get("subject", "Untitled"),
            "start": start_local.isoformat(),
            "end": end_local.isoformat(),
            "location": location,
            "is_online": online,
            "preview": event.get("bodyPreview", "")[:200],
            "source": "teams",
        }

    def _load_cache(self) -> msal.SerializableTokenCache:
        cache = msal.SerializableTokenCache()
        if TOKEN_CACHE_FILE.exists():
            cache.deserialize(TOKEN_CACHE_FILE.read_text())
        return cache

    def _save_cache(self) -> None:
        if self._cache.has_state_changed:
            TOKEN_CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
            TOKEN_CACHE_FILE.write_text(self._cache.serialize())
