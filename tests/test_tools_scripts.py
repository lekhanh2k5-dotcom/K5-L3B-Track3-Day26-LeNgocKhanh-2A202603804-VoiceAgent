"""Test phần thuần Python của tools/synthetic_caller.py và tools/summarize_run.py."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np

TOOLS = Path(__file__).resolve().parents[1] / "tools"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, TOOLS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def test_split_segments_marks_hesitation():
    caller = _load("synthetic_caller")
    assert caller.split_segments("bài lab ngày | hai mươi tư làm gì") == [
        "bài lab ngày",
        "hai mươi tư làm gì",
    ]
    assert caller.split_segments("không ngập ngừng") == ["không ngập ngừng"]


def test_resample_doubles_length_24k_to_48k():
    caller = _load("synthetic_caller")
    pcm = np.array([0, 1000, -1000, 0], dtype=np.int16).tobytes()
    out = caller.resample(pcm)
    assert out.dtype == np.int16 and out.size == 8
    assert caller.silence(0.5).size == 24_000


def test_summarize_run_pairs_turns_with_transcript():
    summ = _load("summarize_run")
    run = {
        "turns": [
            {"question": "q1", "expect": "A", "play_start": 10.0, "play_end": 12.0},
            {"question": "q2", "expect": None, "play_start": 30.0, "play_end": 32.0},
        ],
        "events": [
            {"t": 15.0, "type": "bot-started-speaking"},
            {"t": 31.0, "type": "bot-started-speaking"},  # bot nói khi câu hỏi chưa phát xong
        ],
    }
    records = [
        {"ts": 13.0, "role": "user", "text": "q1"},
        {"ts": 14.0, "role": "tool", "text": "q1", "found": True, "top_question": "A",
         "top_score": 0.9},
        {"ts": 15.0, "role": "latency", "latency_s": 3.2},
        {"ts": 16.0, "role": "assistant", "text": "trả lời"},
        {"ts": 30.5, "role": "user", "text": "q2 nửa đầu"},
        {"ts": 31.5, "role": "user", "text": "q2 nửa sau"},
    ]
    rows = summ.turns_with_records(run, records)
    assert rows[0]["client_latency_s"] == 3.0
    assert rows[0]["tools"] == [("q1", True, "A", 0.9)]
    assert rows[0]["latency_s"] == [3.2]
    assert not rows[0]["cut_off"] and not rows[0]["split"]
    assert rows[1]["cut_off"] and rows[1]["split"]
