"""Text-to-speech — edge-tts neural voices with macOS afplay fallback."""

from __future__ import annotations

import asyncio
import os
import subprocess
import tempfile

try:
    import edge_tts
    EDGE_TTS_AVAILABLE = True
except ImportError:
    EDGE_TTS_AVAILABLE = False

try:
    import pyttsx3
    PYTTSX3_AVAILABLE = True
except ImportError:
    PYTTSX3_AVAILABLE = False


class Speaker:
    def __init__(self, voice: str, rate: str = "+0%", pitch: str = "+0Hz"):
        self.voice = voice
        self.rate = rate
        self.pitch = pitch
        self._fallback_engine = None

    async def speak_async(self, text: str) -> None:
        if EDGE_TTS_AVAILABLE:
            await self._speak_edge(text)
        elif PYTTSX3_AVAILABLE:
            self._speak_pyttsx3(text)
        else:
            print(f"[Manisha] {text}")

    def speak(self, text: str) -> None:
        asyncio.run(self.speak_async(text))

    # ── engines ──────────────────────────────────────────────────────────────

    async def _speak_edge(self, text: str) -> None:
        communicate = edge_tts.Communicate(text, self.voice, rate=self.rate, pitch=self.pitch)
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
            tmp_path = f.name
        try:
            await communicate.save(tmp_path)
            self._play_file(tmp_path)
        finally:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass

    def _speak_pyttsx3(self, text: str) -> None:
        if self._fallback_engine is None:
            self._fallback_engine = pyttsx3.init()
            voices = self._fallback_engine.getProperty("voices")
            for v in voices:
                if "female" in v.name.lower() or "zira" in v.name.lower():
                    self._fallback_engine.setProperty("voice", v.id)
                    break
        self._fallback_engine.say(text)
        self._fallback_engine.runAndWait()

    def _play_file(self, path: str) -> None:
        if os.uname().sysname == "Darwin":
            subprocess.run(["afplay", path], check=False)
        else:
            # Linux
            subprocess.run(["mpg123", "-q", path], check=False)

    # ── voice listing ─────────────────────────────────────────────────────────

    @staticmethod
    async def list_voices(language_prefix: str = "en") -> list[str]:
        if not EDGE_TTS_AVAILABLE:
            return []
        voices = await edge_tts.list_voices()
        return [v["ShortName"] for v in voices if v["ShortName"].startswith(language_prefix)]
