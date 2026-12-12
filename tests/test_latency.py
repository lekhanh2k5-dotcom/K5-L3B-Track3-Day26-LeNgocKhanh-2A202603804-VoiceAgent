"""Bài nâng cao C: đo latency tự động (tracker, thống kê, CLI, observer Pipecat)."""

from __future__ import annotations

import json

import pytest

from voice_agent.cli import main
from voice_agent.latency import (
    LatencyTracker,
    TurnLatency,
    expand_paths,
    load_session_latencies,
    make_latency_observer,
    percentile,
    summarize,
)


def test_tracker_adds_vad_stop_secs():
    tracker = LatencyTracker(vad_stop_secs=0.2)
    tracker.user_started(10.0)
    tracker.user_stopped(12.0)
    turn = tracker.bot_started(13.5)
    assert turn == TurnLatency(response_s=pytest.approx(1.5), latency_s=pytest.approx(1.7))


def test_tracker_ignores_greeting_without_user_turn():
    tracker = LatencyTracker(vad_stop_secs=0.2)
    assert tracker.bot_started(1.0) is None


def test_tracker_resets_when_user_resumes_after_pause():
    tracker = LatencyTracker(vad_stop_secs=0.6)
    tracker.user_stopped(5.0)  # ngập ngừng
    tracker.user_started(5.3)  # nói tiếp -> mốc cũ không còn đúng
    assert tracker.bot_started(5.5) is None
    tracker.user_stopped(8.0)
    assert tracker.bot_started(9.0).response_s == pytest.approx(1.0)


def test_tracker_prefers_stop_secs_reported_by_vad():
    tracker = LatencyTracker(vad_stop_secs=0.2)
    tracker.user_stopped(1.0, stop_secs=1.0)
    assert tracker.bot_started(2.0).latency_s == pytest.approx(2.0)


def test_tracker_counts_each_user_turn_once():
    tracker = LatencyTracker(vad_stop_secs=0.2)
    tracker.user_stopped(1.0)
    assert tracker.bot_started(2.0) is not None
    # Bot nói câu thứ hai trong cùng lượt (sau tool call) -> không tính lại.
    assert tracker.bot_started(3.0) is None


def test_percentile_and_summary():
    values = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0]
    assert percentile(values, 50) == 5.0
    assert percentile(values, 90) == 9.0
    stats = summarize(values)
    assert stats["n"] == 10
    assert stats["mean"] == pytest.approx(5.5)
    assert stats["max"] == 10.0
    assert summarize([]) == {"n": 0}
    with pytest.raises(ValueError):
        percentile([], 50)


def _write_transcript(path, latencies, vad=0.2):
    rows = [{"ts": 0, "session": "s", "role": "config", "text": "session start",
             "llm": "openai:gpt-4.1-mini", "vad_stop_secs": vad}]
    for i, value in enumerate(latencies):
        rows.append({"ts": i, "session": "s", "role": "user", "text": f"câu {i}"})
        rows.append({"ts": i, "session": "s", "role": "latency", "text": f"{value}s",
                     "latency_s": value, "response_s": value - vad, "vad_stop_secs": vad})
        rows.append({"ts": i, "session": "s", "role": "assistant", "text": "trả lời"})
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")


def test_load_session_latencies(tmp_path):
    path = tmp_path / "transcript-a.jsonl"
    _write_transcript(path, [1.2, 1.4, 1.9])
    config, values = load_session_latencies(path)
    assert values == [1.2, 1.4, 1.9]
    assert config["vad_stop_secs"] == 0.2
    assert "ts" not in config and "role" not in config


def test_expand_paths_globs_like_bash(tmp_path):
    for name in ("transcript-a.jsonl", "transcript-b.jsonl", "other.txt"):
        (tmp_path / name).write_text("", encoding="utf-8")
    pattern = str(tmp_path / "transcript-*.jsonl")
    assert [p.name for p in expand_paths([pattern, pattern], tmp_path)] == [
        "transcript-a.jsonl",
        "transcript-b.jsonl",
    ]
    assert [p.name for p in expand_paths([], tmp_path)] == [
        "transcript-a.jsonl",
        "transcript-b.jsonl",
    ]


def test_cli_latency_prints_mean_and_p90(tmp_path, capsys):
    _write_transcript(tmp_path / "transcript-a.jsonl", [1.0, 2.0, 3.0], vad=0.2)
    _write_transcript(tmp_path / "transcript-b.jsonl", [4.0], vad=0.6)
    assert main(["latency", str(tmp_path / "transcript-*.jsonl")]) == 0
    out = capsys.readouterr().out
    assert "mean=2.00s" in out
    assert "vad_stop_secs=0.6" in out
    assert "Tổng 2 phiên" in out
    assert "mean=2.50s" in out


def test_cli_latency_without_transcripts(tmp_path, capsys):
    assert main(["latency", str(tmp_path / "transcript-*.jsonl")]) == 1


async def test_observer_measures_turn_from_pipecat_frames():
    from pipecat.frames.frames import (
        BotStartedSpeakingFrame,
        VADUserStartedSpeakingFrame,
        VADUserStoppedSpeakingFrame,
    )
    from pipecat.observers.base_observer import FramePushed

    turns: list[TurnLatency] = []
    observer = make_latency_observer(0.2, turns.append, clock=lambda: 3.25)

    async def push(frame):
        # Cùng một frame đi qua hai processor: chỉ tính lần đầu.
        for _ in range(2):
            await observer.on_push_frame(
                FramePushed(source=None, destination=None, frame=frame,
                            direction=None, timestamp=0)
            )

    await push(BotStartedSpeakingFrame())  # câu chào: không có lượt người dùng
    await push(VADUserStartedSpeakingFrame(timestamp=0.0))
    # VAD dùng stop_secs của frame (0.6) thay cho giá trị cấu hình (0.2).
    await push(VADUserStoppedSpeakingFrame(stop_secs=0.6, timestamp=2.0))
    await push(BotStartedSpeakingFrame())
    assert len(turns) == 1
    assert turns[0].response_s == pytest.approx(1.25)
    assert turns[0].latency_s == pytest.approx(1.85)
