"""Speech-to-text — faster-whisper running locally, cross-platform."""

from __future__ import annotations

from typing import Optional

import numpy as np

try:
    import sounddevice as sd
    SD_AVAILABLE = True
except ImportError:
    SD_AVAILABLE = False

try:
    from faster_whisper import WhisperModel
    WHISPER_AVAILABLE = True
except ImportError:
    WHISPER_AVAILABLE = False


class Listener:
    def __init__(
        self,
        model_size: str = "small",
        device: str = "cpu",
        language: Optional[str] = None,
        silence_threshold: float = 0.01,
        silence_duration: float = 1.5,
        sample_rate: int = 16000,
        max_record_seconds: int = 30,
    ):
        self.language = language
        self.silence_threshold = silence_threshold
        self.silence_duration = silence_duration
        self.sample_rate = sample_rate
        self.max_record_seconds = max_record_seconds
        self._model: Optional[WhisperModel] = None
        self._model_size = model_size
        self._device = device

    def _ensure_model(self) -> None:
        if self._model is None and WHISPER_AVAILABLE:
            self._model = WhisperModel(
                self._model_size,
                device=self._device,
                compute_type="int8",
            )

    def listen_once(self, max_seconds: int = 30) -> Optional[str]:
        """Record until silence, then transcribe. Returns text or None."""
        if not SD_AVAILABLE:
            return self._text_input_fallback()

        self._ensure_model()
        audio = self._record_until_silence(max_seconds)
        if audio is None or len(audio) < self.sample_rate * 0.3:
            return None

        return self._transcribe(audio)

    def listen_for_wake_word(self, wake_words: list[str], chunk_seconds: float = 2.0) -> bool:
        """Listen in a tight loop for any wake word. Returns True when detected."""
        if not SD_AVAILABLE:
            text = input("").strip().lower()
            return any(w in text for w in wake_words)

        self._ensure_model()
        chunk_size = int(self.sample_rate * chunk_seconds)

        audio_chunk = sd.rec(
            chunk_size,
            samplerate=self.sample_rate,
            channels=1,
            dtype="float32",
            blocking=True,
        )
        text = self._transcribe(audio_chunk.flatten())
        if text is None:
            return False
        return any(w in text.lower() for w in wake_words)

    # ── internals ─────────────────────────────────────────────────────────────

    def _record_until_silence(self, max_seconds: int) -> Optional[np.ndarray]:
        chunks: list[np.ndarray] = []
        silent_frames = 0
        frames_per_chunk = int(self.sample_rate * 0.1)
        silence_frames_needed = int(self.silence_duration / 0.1)
        max_frames = int(max_seconds / 0.1)

        with sd.InputStream(samplerate=self.sample_rate, channels=1, dtype="float32") as stream:
            has_speech = False
            for _ in range(max_frames):
                chunk, _ = stream.read(frames_per_chunk)
                rms = float(np.sqrt(np.mean(chunk ** 2)))
                chunks.append(chunk.flatten())

                if rms > self.silence_threshold:
                    has_speech = True
                    silent_frames = 0
                else:
                    silent_frames += 1

                if has_speech and silent_frames >= silence_frames_needed:
                    break

        if not has_speech:
            return None

        return np.concatenate(chunks)

    def _transcribe(self, audio: np.ndarray) -> Optional[str]:
        if self._model is None:
            return None
        try:
            segments, _ = self._model.transcribe(
                audio,
                language=self.language,
                vad_filter=True,
            )
            text = " ".join(seg.text for seg in segments).strip()
            return text if text else None
        except Exception:
            return None

    def _text_input_fallback(self) -> Optional[str]:
        try:
            return input("You: ").strip() or None
        except EOFError:
            return None
