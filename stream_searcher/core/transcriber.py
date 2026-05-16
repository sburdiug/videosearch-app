from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from stream_searcher.settings import DEFAULT_MODEL_SIZE


class TranscriptionError(RuntimeError):
    """Raised when transcription fails."""


@dataclass(slots=True)
class TranscriptChunk:
    start_time: float
    end_time: float
    text: str


class Transcriber:
    def __init__(
        self,
        model_size: str = DEFAULT_MODEL_SIZE,
        device: str = "auto",
        compute_type: str = "int8",
    ) -> None:
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self._model = None

    def set_model_size(self, model_size: str) -> None:
        if model_size != self.model_size:
            self.model_size = model_size
            self._model = None

    def _get_model(self):
        if self._model is not None:
            return self._model
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise TranscriptionError(
                "faster-whisper is not installed. Run: pip install faster-whisper"
            ) from exc

        self._model = WhisperModel(
            self.model_size,
            device=self.device,
            compute_type=self.compute_type,
        )
        return self._model

    def transcribe(
        self,
        audio_path: Path,
        *,
        progress_callback: Callable[[float], None] | None = None,
        total_duration: float | None = None,
    ) -> list[TranscriptChunk]:
        model = self._get_model()
        try:
            segments, _ = model.transcribe(
                str(audio_path),
                beam_size=5,
                vad_filter=True,
            )
        except Exception as exc:  # noqa: BLE001
            raise TranscriptionError(f"faster-whisper failed: {exc}") from exc

        result: list[TranscriptChunk] = []
        known_duration = float(total_duration) if total_duration and total_duration > 0 else None
        for segment in segments:
            text = segment.text.strip()
            if not text:
                continue
            result.append(
                TranscriptChunk(
                    start_time=float(segment.start),
                    end_time=float(segment.end),
                    text=text,
                )
            )
            if progress_callback and known_duration:
                percent = (float(segment.end) / known_duration) * 100.0
                progress_callback(max(0.0, min(99.0, percent)))
        return result
