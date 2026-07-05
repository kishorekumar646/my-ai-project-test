"""Central configuration model using Pydantic."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv()

PROJECT_ROOT = Path(__file__).parent.parent


class VoiceProfile(BaseModel):
    voice: str
    rate: str = "+0%"
    pitch: str = "+0Hz"


class VoiceConfig(BaseModel):
    engine: str = "edge-tts"
    profiles: dict[str, VoiceProfile] = {}
    active_profile: str = "english_female"

    @property
    def active(self) -> VoiceProfile:
        return self.profiles.get(
            self.active_profile,
            VoiceProfile(voice="en-US-JennyNeural"),
        )


class STTConfig(BaseModel):
    model: str = "small"
    device: str = "cpu"
    language: Optional[str] = None
    vad_filter: bool = True
    silence_threshold: float = 0.01
    silence_duration: float = 1.5
    max_record_seconds: int = 30


class PersonalityConfig(BaseModel):
    profile: str = "friendly"
    language: str = "english"
    response_style: str = "concise"


class ManishaConfig(BaseModel):
    name: str = "Manisha"
    nickname: str = "Manu"
    wake_words: list[str] = ["hey manu", "hey manisha", "manu"]


class UserConfig(BaseModel):
    name: str = "Kishore"
    timezone: str = "Asia/Kolkata"


class AIConfig(BaseModel):
    model: str = "claude-sonnet-4-6"
    max_tokens: int = 1024
    temperature: float = 0.7
    max_history_turns: int = 20


class ScreenConfig(BaseModel):
    capture_on_request: bool = True
    monitor_index: int = 1


class AppConfig(BaseModel):
    manisha: ManishaConfig = ManishaConfig()
    personality: PersonalityConfig = PersonalityConfig()
    voice: VoiceConfig = VoiceConfig()
    stt: STTConfig = STTConfig()
    user: UserConfig = UserConfig()
    ai: AIConfig = AIConfig()
    screen: ScreenConfig = ScreenConfig()
    tasks_file: str = "data/tasks.json"
    calendar_file: str = "data/calendar.json"

    @property
    def anthropic_api_key(self) -> str:
        key = os.getenv("ANTHROPIC_API_KEY", "")
        if not key:
            raise ValueError("ANTHROPIC_API_KEY not set in environment or .env file")
        return key

    def resolve(self, relative_path: str) -> Path:
        return PROJECT_ROOT / relative_path


def load_config(config_path: Optional[Path] = None) -> AppConfig:
    if config_path is None:
        config_path = PROJECT_ROOT / "config" / "settings.yaml"

    if not config_path.exists():
        return AppConfig()

    with open(config_path) as f:
        raw = yaml.safe_load(f)

    tasks_file = raw.pop("tasks", {}).get("storage_file", "data/tasks.json")
    calendar_file = raw.pop("calendar", {}).get("storage_file", "data/calendar.json")
    raw.pop("logging", None)

    cfg = AppConfig(**raw, tasks_file=tasks_file, calendar_file=calendar_file)

    if name := os.getenv("MANISHA_USER_NAME"):
        cfg.user.name = name
    if profile := os.getenv("MANISHA_VOICE_PROFILE"):
        cfg.voice.active_profile = profile
    if personality := os.getenv("MANISHA_PERSONALITY"):
        cfg.personality.profile = personality

    return cfg
