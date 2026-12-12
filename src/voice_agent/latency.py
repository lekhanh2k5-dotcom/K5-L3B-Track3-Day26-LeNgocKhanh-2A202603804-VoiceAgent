"""Đo latency tự động cho từng lượt (bài nâng cao C).

Latency của một lượt = từ lúc người dùng ngừng nói đến lúc bot bắt đầu phát âm thanh.

Pipecat không biết chính xác lúc người dùng ngừng nói: VAD chỉ phát
``VADUserStoppedSpeakingFrame`` sau khi đã im lặng đủ ``VAD_STOP_SECS``. Vì vậy:

    response_s = BotStartedSpeakingFrame - VADUserStoppedSpeakingFrame  (đo được)
    latency_s  = response_s + VAD_STOP_SECS  (ước lượng từ lúc ngừng nói)

``response_s`` gồm smart-turn + STT + LLM (cả tool call) + TTS âm thanh đầu. Không gồm thời gian
mạng WebRTC và buffer phát của trình duyệt (thường vài chục ms).

Phần logic (``LatencyTracker``, ``summarize``, ``latency_records``) viết thuần Python để test
offline. Observer Pipecat chỉ là lớp mỏng, import Pipecat khi được gọi.
"""

from __future__ import annotations

import glob
import math
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

from .transcript import read_transcript

LATENCY_ROLE = "latency"
CONFIG_ROLE = "config"


@dataclass(frozen=True)
class TurnLatency:
    response_s: float
    latency_s: float


class LatencyTracker:
    """Ghép mỗi lần bot bắt đầu nói với lần người dùng ngừng nói gần nhất trước đó.

    - Người dùng nói tiếp sau một quãng ngập ngừng (VAD started lại) thì huỷ mốc cũ.
    - Bot nói mà không có mốc người dùng (câu chào đầu phiên) thì bỏ qua.
    """

    def __init__(self, vad_stop_secs: float):
        self.vad_stop_secs = vad_stop_secs
        self._user_stopped_at: float | None = None
        self._stop_secs = vad_stop_secs

    def user_started(self, t: float) -> None:
        self._user_stopped_at = None

    def user_stopped(self, t: float, stop_secs: float | None = None) -> None:
        """``t``: lúc VAD kết luận người dùng đã ngừng; ``stop_secs``: quãng im lặng VAD đã chờ."""
        self._user_stopped_at = t
        self._stop_secs = stop_secs if stop_secs else self.vad_stop_secs

    def bot_started(self, t: float) -> TurnLatency | None:
        if self._user_stopped_at is None:
            return None
        response = max(0.0, t - self._user_stopped_at)
        self._user_stopped_at = None
        return TurnLatency(response_s=response, latency_s=response + self._stop_secs)


def percentile(values: list[float], q: float) -> float:
    """Nearest-rank percentile (q trong [0, 100])."""
    if not values:
        raise ValueError("percentile của danh sách rỗng")
    ordered = sorted(values)
    rank = max(1, math.ceil(q / 100 * len(ordered)))
    return ordered[rank - 1]


def summarize(values: Iterable[float]) -> dict[str, float]:
    data = list(values)
    if not data:
        return {"n": 0}
    return {
        "n": len(data),
        "mean": sum(data) / len(data),
        "p50": percentile(data, 50),
        "p90": percentile(data, 90),
        "max": max(data),
    }


def latency_records(records: list[dict]) -> list[dict]:
    return [r for r in records if r.get("role") == LATENCY_ROLE and "latency_s" in r]


def session_config(records: list[dict]) -> dict:
    for r in records:
        if r.get("role") == CONFIG_ROLE:
            return {k: v for k, v in r.items() if k not in ("ts", "session", "role", "text")}
    return {}


def expand_paths(patterns: list[str], default_dir: Path) -> list[Path]:
    """PowerShell không tự mở rộng ``*``: tự glob, bỏ trùng, giữ thứ tự."""
    if not patterns:
        patterns = [str(default_dir / "transcript-*.jsonl")]
    seen: dict[Path, None] = {}
    for pattern in patterns:
        matches = sorted(glob.glob(pattern)) if any(c in pattern for c in "*?[") else [pattern]
        for m in matches:
            seen.setdefault(Path(m), None)
    return list(seen)


def load_session_latencies(path: Path) -> tuple[dict, list[float]]:
    records = read_transcript(path)
    return session_config(records), [float(r["latency_s"]) for r in latency_records(records)]


# --------------------------------------------------------------------------- Pipecat adapter
def make_latency_observer(
    vad_stop_secs: float,
    on_turn: Callable[[TurnLatency], None],
    clock: Callable[[], float] = time.time,
):
    """Observer Pipecat gọi ``on_turn`` mỗi khi đo xong một lượt.

    Mốc người dùng ngừng nói lấy từ ``frame.timestamp`` và ``frame.stop_secs`` của
    ``VADUserStoppedSpeakingFrame`` (wall-clock lúc VAD kết luận), mốc bot nói lấy bằng ``clock``
    (mặc định ``time.time``) lúc observer thấy ``BotStartedSpeakingFrame`` lần đầu.
    """
    from pipecat.frames.frames import (
        BotStartedSpeakingFrame,
        VADUserStartedSpeakingFrame,
        VADUserStoppedSpeakingFrame,
    )
    from pipecat.observers.base_observer import BaseObserver, FramePushed

    class LatencyObserver(BaseObserver):
        def __init__(self):
            super().__init__()
            self.tracker = LatencyTracker(vad_stop_secs)
            # Một frame đi qua nhiều processor -> observer thấy nhiều lần; chỉ tính lần đầu.
            self._seen: set[int] = set()

        async def on_push_frame(self, data: FramePushed) -> None:
            frame = data.frame
            if not isinstance(
                frame,
                VADUserStartedSpeakingFrame | VADUserStoppedSpeakingFrame | BotStartedSpeakingFrame,
            ):
                return
            if frame.id in self._seen:
                return
            self._seen.add(frame.id)
            if isinstance(frame, VADUserStartedSpeakingFrame):
                self.tracker.user_started(frame.timestamp)
            elif isinstance(frame, VADUserStoppedSpeakingFrame):
                self.tracker.user_stopped(frame.timestamp, frame.stop_secs)
            else:
                turn = self.tracker.bot_started(clock())
                if turn is not None:
                    on_turn(turn)

    return LatencyObserver()
