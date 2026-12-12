"""Người gọi tổng hợp: hỏi voice agent bằng giọng TTS qua WebRTC, không cần micro.

Dùng để đo CP4/CP5 tự động trên **pipeline thật** (``voice-agent run`` đang chạy): câu hỏi được
đọc bằng TTS (giọng khác giọng bot), phát vào track micro của một client WebRTC (aiortc) giống
trình duyệt. Bot ghi transcript + latency như phiên thật vào ``logs/transcript-*.jsonl``; script
ghi thêm timeline sự kiện RTVI vào ``logs/synthetic-*.json``.

Giới hạn (ghi rõ trong docs): giọng hỏi là giọng tổng hợp, rõ hơn giọng người; không có tiếng
vọng từ loa vào micro; không đo được mạng thật vì chạy trên localhost.

Cú pháp câu hỏi trong file JSON (list):
    {"question": "bài lab ngày | hai mươi tư làm gì"}   # "|" = ngập ngừng PAUSE_SECS giây
    {"question": "...", "interrupt": "thôi cho mình hỏi câu khác"}  # nói chen khi bot đang nói

Chạy:  python tools/synthetic_caller.py eval/questions.json --label baseline
"""

from __future__ import annotations

import argparse
import asyncio
import fractions
import json
import os
import time
import uuid
from pathlib import Path

import httpx
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "logs" / "synthetic_audio"
IN_RATE = 24_000  # PCM từ TTS
OUT_RATE = 48_000  # WebRTC
FRAME_SAMPLES = 960  # 20 ms @ 48 kHz
PAUSE_SECS = 0.5
CALLER_VOICE = "vi-VN-Grant:MAI-Voice-2.1-Flash"  # giọng nam, khác giọng bot (Harper)
CALLER_MODEL = "microsoft/mai-voice-2.1-flash"


# ----------------------------------------------------------------------------- audio helpers
def split_segments(text: str) -> list[str]:
    return [part.strip() for part in text.split("|") if part.strip()]


def resample(pcm: bytes, src: int = IN_RATE, dst: int = OUT_RATE) -> np.ndarray:
    samples = np.frombuffer(pcm, dtype=np.int16).astype(np.float32)
    if samples.size == 0:
        return samples.astype(np.int16)
    n_out = int(round(samples.size * dst / src))
    x_new = np.linspace(0, samples.size - 1, n_out)
    return np.interp(x_new, np.arange(samples.size), samples).astype(np.int16)


def silence(secs: float) -> np.ndarray:
    return np.zeros(int(secs * OUT_RATE), dtype=np.int16)


def tts_pcm(text: str, api_key: str, base_url: str) -> bytes:
    """PCM 24 kHz của một đoạn, cache theo nội dung để chạy lại không tốn tiền."""
    CACHE.mkdir(parents=True, exist_ok=True)
    key = uuid.uuid5(uuid.NAMESPACE_URL, f"{CALLER_MODEL}|{CALLER_VOICE}|{text}").hex
    path = CACHE / f"{key}.pcm"
    if path.exists():
        return path.read_bytes()
    r = httpx.post(
        f"{base_url.rstrip('/')}/audio/speech",
        headers={"Authorization": f"Bearer {api_key}"},
        json={"model": CALLER_MODEL, "voice": CALLER_VOICE, "input": text,
              "response_format": "pcm"},
        timeout=60,
    )
    r.raise_for_status()
    path.write_bytes(r.content)
    return r.content


def utterance(text: str, api_key: str, base_url: str) -> np.ndarray:
    parts: list[np.ndarray] = []
    for i, seg in enumerate(split_segments(text)):
        if i:
            parts.append(silence(PAUSE_SECS))
        parts.append(resample(tts_pcm(seg, api_key, base_url)))
    return np.concatenate(parts)


def frame_to_mono(frame) -> np.ndarray:
    """av.AudioFrame (s16 packed, có thể stereo) -> mono int16 @ OUT_RATE."""
    channels = len(frame.layout.channels)
    data = frame.to_ndarray().reshape(-1, channels).astype(np.float32).mean(axis=1)
    if frame.sample_rate != OUT_RATE:
        data = resample(data.astype(np.int16).tobytes(), frame.sample_rate, OUT_RATE)
    return data.astype(np.int16)


class Recorder:
    """Ghi hai luồng (tiếng hỏi gửi đi, tiếng bot nhận về) theo đồng hồ thật rồi trộn.

    Mỗi khối đặt ở vị trí ``max(cuối khối trước, thời điểm đến)`` để jitter mạng không làm
    chồng hay nén thời gian.
    """

    def __init__(self):
        self.t0: float | None = None
        self.streams: dict[str, list[tuple[int, np.ndarray]]] = {"mic": [], "bot": []}
        self.ends: dict[str, int] = {"mic": 0, "bot": 0}

    def add(self, stream: str, t: float, samples: np.ndarray) -> None:
        if self.t0 is None:
            self.t0 = t
        pos = max(self.ends[stream], int((t - self.t0) * OUT_RATE) - samples.size)
        pos = max(pos, 0)
        self.streams[stream].append((pos, samples))
        self.ends[stream] = pos + samples.size

    def mix(self) -> np.ndarray:
        length = max(self.ends.values(), default=0)
        out = np.zeros(length, dtype=np.int32)
        for chunks in self.streams.values():
            for pos, samples in chunks:
                out[pos : pos + samples.size] += samples
        return np.clip(out, -32768, 32767).astype(np.int16)

    def save(self, path: Path) -> float:
        import wave

        audio = self.mix()
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(OUT_RATE)
            w.writeframes(audio.tobytes())
        return self.t0 or 0.0


# ----------------------------------------------------------------------------- WebRTC client
class Caller:
    def __init__(self, server: str):
        from aiortc import MediaStreamTrack, RTCPeerConnection

        caller = self

        class MicTrack(MediaStreamTrack):
            kind = "audio"

            def __init__(self):
                super().__init__()
                self.pts = 0
                self.start: float | None = None

            async def recv(self):
                import av

                if self.start is None:
                    self.start = time.time()
                wait = self.start + self.pts / OUT_RATE - time.time()
                if wait > 0:
                    await asyncio.sleep(wait)
                chunk = caller.next_chunk()
                caller.recorder.add("mic", time.time(), chunk)
                frame = av.AudioFrame.from_ndarray(chunk.reshape(1, -1), format="s16",
                                                   layout="mono")
                frame.sample_rate = OUT_RATE
                frame.pts = self.pts
                frame.time_base = fractions.Fraction(1, OUT_RATE)
                self.pts += FRAME_SAMPLES
                return frame

        self.server = server.rstrip("/")
        self.pc = RTCPeerConnection()
        self.pc.addTrack(MicTrack())
        self.pc.addTransceiver("video", direction="recvonly")
        self.channel = self.pc.createDataChannel("chat", ordered=True)
        self.queue = np.zeros(0, dtype=np.int16)
        self.playing_until = 0.0
        self.events: list[dict] = []
        self.bot_speaking = False
        self.bot_started = asyncio.Event()
        self.bot_stopped = asyncio.Event()
        self.ready = asyncio.Event()
        self.recorder = Recorder()

        @self.pc.on("track")
        def on_track(track):
            if track.kind == "audio":
                asyncio.ensure_future(self._drain(track))

        @self.channel.on("open")
        def on_open():
            self.channel.send(json.dumps({
                "label": "rtvi-ai", "type": "client-ready", "id": uuid.uuid4().hex[:8],
                "data": {"version": "1.0.0", "about": {"library": "synthetic-caller"}},
            }))
            asyncio.ensure_future(self._ping())

        @self.channel.on("message")
        def on_message(message):
            try:
                msg = json.loads(message)
            except (TypeError, ValueError):
                return
            kind = msg.get("type", "")
            if kind in ("bot-started-speaking", "bot-stopped-speaking",
                        "user-started-speaking", "user-stopped-speaking",
                        "user-transcription", "bot-ready", "error"):
                data = msg.get("data") or {}
                if kind == "user-transcription" and not data.get("final", True):
                    return
                self.events.append({"t": round(time.time(), 3), "type": kind,
                                    **({"text": data["text"]} if "text" in data else {})})
            if kind == "bot-ready":
                self.ready.set()
            elif kind == "bot-started-speaking":
                self.bot_speaking = True
                self.bot_stopped.clear()
                self.bot_started.set()
            elif kind == "bot-stopped-speaking":
                self.bot_speaking = False
                self.bot_started.clear()
                self.bot_stopped.set()

    def next_chunk(self) -> np.ndarray:
        chunk = self.queue[:FRAME_SAMPLES]
        self.queue = self.queue[FRAME_SAMPLES:]
        if chunk.size < FRAME_SAMPLES:
            chunk = np.concatenate([chunk, np.zeros(FRAME_SAMPLES - chunk.size, np.int16)])
        return chunk

    def play(self, audio: np.ndarray) -> float:
        """Đưa âm thanh vào micro, trả về số giây phát."""
        self.queue = np.concatenate([self.queue, audio])
        secs = audio.size / OUT_RATE
        self.playing_until = time.time() + self.queue.size / OUT_RATE
        return secs

    async def _drain(self, track):
        try:
            while True:
                frame = await track.recv()
                self.recorder.add("bot", time.time(), frame_to_mono(frame))
        except Exception:  # noqa: BLE001 - track đóng khi ngắt kết nối
            return

    async def _ping(self):
        while self.channel.readyState == "open":
            self.channel.send(f"ping: {time.time()}")
            await asyncio.sleep(1)

    async def connect(self):
        await self.pc.setLocalDescription(await self.pc.createOffer())
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(f"{self.server}/api/offer", json={
                "sdp": self.pc.localDescription.sdp, "type": self.pc.localDescription.type})
            r.raise_for_status()
            answer = r.json()
        from aiortc import RTCSessionDescription

        await self.pc.setRemoteDescription(RTCSessionDescription(answer["sdp"], answer["type"]))

    async def close(self):
        await self.pc.close()


async def wait_event(event: asyncio.Event, timeout: float) -> bool:
    try:
        await asyncio.wait_for(event.wait(), timeout)
        return True
    except TimeoutError:
        return False


async def run(args) -> Path:
    api_key = os.environ["OPENAI_API_KEY"]
    base_url = os.environ.get("TTS_BASE_URL") or "https://openrouter.ai/api/v1"
    cases = [c for f in args.questions for c in json.loads(Path(f).read_text(encoding="utf-8"))]
    cases = cases[args.skip :]
    if args.limit:
        cases = cases[: args.limit]
    audio = [(c, utterance(c["question"], api_key, base_url),
              utterance(c["interrupt"], api_key, base_url) if c.get("interrupt") else None)
             for c in cases]

    caller = Caller(args.server)
    await caller.connect()
    await wait_event(caller.ready, 20)
    # Câu chào: chờ bot nói xong (nếu có).
    if await wait_event(caller.bot_started, 10):
        await wait_event(caller.bot_stopped, 30)
    await asyncio.sleep(1.0)

    turns = []
    for case, clip, interrupt in audio:
        caller.bot_stopped.clear()
        caller.bot_started.clear()
        t0 = time.time()
        secs = caller.play(clip)
        print(f"→ {case['question']!r} ({secs:.1f}s)", flush=True)
        turn = {"question": case["question"], "expect": case.get("expect"),
                "play_start": round(t0, 3), "play_end": round(t0 + secs, 3)}
        if interrupt is not None and await wait_event(caller.bot_started, 20):
            await asyncio.sleep(args.interrupt_after)
            turn["interrupt_at"] = round(time.time(), 3)
            turn["interrupt"] = case["interrupt"]
            caller.bot_stopped.clear()
            caller.bot_started.clear()
            caller.play(interrupt)
            print(f"   ↯ chen ngang: {case['interrupt']!r}", flush=True)
        # Chờ bot trả lời xong; bot có thể nói nhiều đoạn (trước/sau tool call).
        await wait_event(caller.bot_started, 25)
        while True:
            await wait_event(caller.bot_stopped, 40)
            caller.bot_started.clear()
            if not await wait_event(caller.bot_started, args.settle):
                break
            caller.bot_stopped.clear()
        turn["done"] = round(time.time(), 3)
        turns.append(turn)
        await asyncio.sleep(0.5)

    await asyncio.sleep(1.0)
    await caller.close()
    out = ROOT / "logs" / f"synthetic-{args.label}-{time.strftime('%H%M%S')}.json"
    record: dict = {}
    if args.record:
        wav = out.with_suffix(".wav")
        record = {"wav": wav.name, "t0": caller.recorder.save(wav)}
    out.write_text(json.dumps({"label": args.label, "turns": turns, "events": caller.events,
                               "cases": cases, **({"record": record} if record else {})},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def main() -> None:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env", override=False)
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("questions", nargs="+", help="Một hoặc nhiều file JSON list câu hỏi")
    parser.add_argument("--label", default="run")
    parser.add_argument("--server", default="http://localhost:7860")
    parser.add_argument("--skip", type=int, default=0, help="Bỏ qua N câu đầu (chạy tiếp phiên dở)")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--settle", type=float, default=2.5,
                        help="Im lặng bao lâu sau khi bot dừng thì coi là xong lượt")
    parser.add_argument("--interrupt-after", type=float, default=1.5)
    parser.add_argument("--record", action="store_true",
                        help="Ghi âm cả phiên (tiếng hỏi + tiếng bot) ra logs/synthetic-*.wav")
    args = parser.parse_args()
    out = asyncio.run(run(args))
    print(f"Timeline: {out}")


if __name__ == "__main__":
    main()
