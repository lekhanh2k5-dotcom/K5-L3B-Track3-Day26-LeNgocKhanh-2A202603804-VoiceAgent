"""TTS qua endpoint ``/audio/speech`` tương thích OpenAI (OpenRouter, LiteLLM, vLLM...).

Vì sao cần: ``OpenAIRealtimeTTSService`` dùng WebSocket Realtime mà endpoint tương thích không có,
còn ``OpenAITTSService`` (HTTP, đã deprecated từ Pipecat 1.18) chỉ nhận tên giọng của OpenAI
(``alloy``, ``marin``...) nên từ chối giọng của provider khác như
``vi-VN-Harper:MAI-Voice-2.1-Flash``. Service này giữ cách gọi HTTP streaming PCM 24 kHz nhưng
gửi nguyên ``TTS_VOICE``.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator
from dataclasses import dataclass, field
from typing import Any

from loguru import logger
from openai import AsyncOpenAI, OpenAIError
from pipecat.frames.frames import ErrorFrame, Frame, TTSAudioRawFrame
from pipecat.services.settings import TTSSettings
from pipecat.services.tts_service import TTSService
from pipecat.utils.types import NOT_GIVEN, NotGiven

SAMPLE_RATE = 24_000


@dataclass
class CompatibleTTSSettings(TTSSettings):
    instructions: str | None | NotGiven = field(default_factory=lambda: NOT_GIVEN)
    speed: float | None | NotGiven = field(default_factory=lambda: NOT_GIVEN)


class OpenAICompatibleTTSService(TTSService):
    Settings = CompatibleTTSSettings
    _settings: CompatibleTTSSettings

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str,
        settings: CompatibleTTSSettings,
        client: Any | None = None,
        **kwargs: Any,
    ):
        default_settings = CompatibleTTSSettings(
            model=None, voice=None, language=None, instructions=None, speed=None
        )
        default_settings.apply_update(settings)
        super().__init__(
            sample_rate=SAMPLE_RATE,
            push_start_frame=True,
            push_stop_frames=True,
            settings=default_settings,
            **kwargs,
        )
        self._client = client or AsyncOpenAI(api_key=api_key, base_url=base_url)

    def can_generate_metrics(self) -> bool:
        return True

    def request_params(self, text: str) -> dict[str, Any]:
        s = self._settings
        params: dict[str, Any] = {
            "input": text,
            "model": s.model,
            "voice": s.voice,
            "response_format": "pcm",
        }
        if s.instructions:
            params["instructions"] = s.instructions
        if s.speed:
            params["speed"] = s.speed
        return params

    async def run_tts(self, text: str, context_id: str) -> AsyncGenerator[Frame, None]:
        try:
            async with self._client.audio.speech.with_streaming_response.create(
                **self.request_params(text)
            ) as r:
                if r.status_code != 200:
                    error = await r.text()
                    logger.error(f"{self} lỗi TTS (HTTP {r.status_code}): {error}")
                    yield ErrorFrame(error=f"TTS HTTP {r.status_code}: {error}")
                    return
                await self.start_tts_usage_metrics(text)
                async for chunk in r.iter_bytes(self.chunk_size):
                    if chunk:
                        await self.stop_ttfb_metrics()
                        yield TTSAudioRawFrame(chunk, self.sample_rate, 1, context_id=context_id)
        except OpenAIError as exc:
            yield ErrorFrame(error=f"TTS lỗi: {exc}")
