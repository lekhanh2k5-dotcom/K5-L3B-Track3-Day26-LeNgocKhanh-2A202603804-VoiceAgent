"""STT/TTS qua endpoint tương thích OpenAI (OpenRouter...): config, factory, TTS HTTP."""

from __future__ import annotations

import pytest

from voice_agent.config import ConfigError, load_config
from voice_agent.services import build_stt, build_tts

OPENROUTER = "https://openrouter.ai/api/v1"
COMPAT_ENV = {
    "STT_BASE_URL": OPENROUTER,
    "STT_MODEL": "openai/gpt-4o-mini-transcribe",
    "TTS_BASE_URL": OPENROUTER,
    "TTS_MODEL": "microsoft/mai-voice-2.1-flash",
    "TTS_VOICE": "vi-VN-Harper:MAI-Voice-2.1-Flash",
}


def test_compatible_endpoints_build_http_tts_and_custom_stt(base_env):
    cfg = load_config({**base_env, **COMPAT_ENV})
    cfg.validate()
    stt = build_stt(cfg)
    tts = build_tts(cfg)
    assert type(stt).__name__ == "OpenAISTTService"
    assert "openrouter.ai" in str(stt._client.base_url)
    assert type(tts).__name__ == "OpenAICompatibleTTSService"
    assert "openrouter.ai" in str(tts._client.base_url)


def test_without_base_url_tts_stays_realtime(base_env):
    assert type(build_tts(load_config(base_env))).__name__ == "OpenAIRealtimeTTSService"


@pytest.mark.parametrize("kind", ["STT", "TTS"])
def test_base_url_requires_explicit_model(base_env, kind):
    env = {**base_env, **COMPAT_ENV, f"{kind}_MODEL": ""}
    with pytest.raises(ConfigError, match=f"{kind}_BASE_URL đã đặt thì phải đặt {kind}_MODEL"):
        load_config(env).validate()


def test_base_url_only_for_openai_provider(base_env):
    env = {**base_env, **COMPAT_ENV, "STT_PROVIDER": "deepgram", "DEEPGRAM_API_KEY": "dg"}
    with pytest.raises(ConfigError, match="STT_BASE_URL chỉ dùng với STT_PROVIDER=openai"):
        load_config(env).validate()


def test_summary_shows_base_urls(base_env):
    summary = load_config({**base_env, **COMPAT_ENV}).summary()
    assert OPENROUTER in summary["stt"]
    assert OPENROUTER in summary["tts"]


class _FakeStream:
    def __init__(self, chunks: list[bytes], status: int = 200):
        self.chunks, self.status_code = chunks, status

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def text(self):
        return "lỗi giả"

    async def iter_bytes(self, size):
        for chunk in self.chunks:
            yield chunk


class _FakeClient:
    """Thay AsyncOpenAI: ghi lại tham số gửi đi, trả về PCM giả."""

    def __init__(self, stream: _FakeStream):
        self.sent: dict = {}
        outer = self

        class _Speech:
            class with_streaming_response:  # noqa: N801 - giống tên thuộc tính của SDK
                @staticmethod
                def create(**params):
                    outer.sent = params
                    return stream

        self.audio = type("Audio", (), {"speech": _Speech})()


def _service(base_env, stream):
    from voice_agent.compat_tts import OpenAICompatibleTTSService

    cfg = load_config({**base_env, **COMPAT_ENV, "TTS_INSTRUCTIONS": "giọng ấm"})
    client = _FakeClient(stream)
    tts = OpenAICompatibleTTSService(
        api_key="x",
        base_url=OPENROUTER,
        client=client,
        settings=OpenAICompatibleTTSService.Settings(
            model=cfg.tts_model,
            voice=cfg.tts_voice,
            speed=cfg.tts_speed,
            instructions=cfg.tts_instructions,
        ),
    )
    tts._sample_rate = 24_000  # setup() của pipeline làm việc này
    return tts, client


async def test_tts_sends_non_openai_voice_and_yields_audio(base_env):
    from pipecat.frames.frames import TTSAudioRawFrame

    tts, client = _service(base_env, _FakeStream([b"\x01\x00" * 10, b"", b"\x02\x00" * 5]))
    frames = [f async for f in tts.run_tts("Xin chào", "ctx")]
    assert client.sent == {
        "input": "Xin chào",
        "model": "microsoft/mai-voice-2.1-flash",
        "voice": "vi-VN-Harper:MAI-Voice-2.1-Flash",
        "response_format": "pcm",
        "instructions": "giọng ấm",
        "speed": 1.0,
    }
    audio = [f for f in frames if isinstance(f, TTSAudioRawFrame)]
    assert [len(f.audio) for f in audio] == [20, 10]
    assert all(f.sample_rate == 24_000 and f.num_channels == 1 for f in audio)


async def test_tts_http_error_becomes_error_frame(base_env):
    from pipecat.frames.frames import ErrorFrame

    tts, _ = _service(base_env, _FakeStream([], status=402))
    frames = [f async for f in tts.run_tts("Xin chào", "ctx")]
    assert len(frames) == 1 and isinstance(frames[0], ErrorFrame)
    assert "402" in frames[0].error


def test_stt_prompt_passed_to_openai_stt(base_env):
    cfg = load_config({**base_env, **COMPAT_ENV, "STT_PROMPT": "Thuật ngữ: GRPO, DAPO"})
    cfg.validate()
    assert build_stt(cfg)._settings.prompt == "Thuật ngữ: GRPO, DAPO"


def test_stt_prompt_only_for_openai(base_env):
    env = {**base_env, "STT_PROVIDER": "deepgram", "DEEPGRAM_API_KEY": "dg", "STT_MODEL": "",
           "STT_PROMPT": "GRPO"}
    with pytest.raises(ConfigError, match="STT_PROMPT chỉ dùng với STT_PROVIDER=openai"):
        load_config(env).validate()
