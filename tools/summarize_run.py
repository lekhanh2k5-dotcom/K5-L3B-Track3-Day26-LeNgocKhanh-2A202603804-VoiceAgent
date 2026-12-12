"""Tóm tắt một lần chạy synthetic_caller: ghép timeline client với transcript của bot.

    python tools/summarize_run.py logs/synthetic-<label>-*.json logs/transcript-<id>.jsonl

In mỗi lượt: câu hỏi, STT nghe được, tool (query/found/mục top), câu trả lời, latency theo
observer của bot (``latency_s``) và theo đồng hồ client (``bot-started-speaking`` RTVI trừ lúc phát
xong âm thanh câu hỏi), số lần bot trả lời giữa chừng câu hỏi (bị cắt lời) và số câu bị chốt
lượt giữa chừng (``split``: một câu hỏi thành nhiều lượt user).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from voice_agent.latency import summarize  # noqa: E402
from voice_agent.transcript import read_transcript  # noqa: E402


def turns_with_records(run: dict, records: list[dict]) -> list[dict]:
    turns = run["turns"]
    out = []
    for i, turn in enumerate(turns):
        start = turn["play_start"]
        end = turns[i + 1]["play_start"] if i + 1 < len(turns) else float("inf")
        recs = [r for r in records if start <= r["ts"] < end]
        events = [e for e in run["events"] if start <= e["t"] < end]
        bot_starts = [e["t"] for e in events if e["type"] == "bot-started-speaking"]
        early = [t for t in bot_starts if t < turn["play_end"]]
        after = [t for t in bot_starts if t >= turn["play_end"]]
        interrupt_at = turn.get("interrupt_at")
        stop_after_interrupt = None
        if interrupt_at:
            stops = [e["t"] for e in events
                     if e["type"] == "bot-stopped-speaking" and e["t"] >= interrupt_at]
            stop_after_interrupt = round(stops[0] - interrupt_at, 2) if stops else None
        out.append({
            "question": turn["question"],
            "expect": turn.get("expect"),
            "heard": " / ".join(r["text"] for r in recs if r["role"] == "user"),
            "tools": [(r["text"], r.get("found"), r.get("top_question"), r.get("top_score"))
                      for r in recs if r["role"] == "tool"],
            "answer": " / ".join(r["text"] for r in recs if r["role"] == "assistant"),
            "interrupted": any(r.get("interrupted") for r in recs if r["role"] == "assistant"),
            "latency_s": [r["latency_s"] for r in recs if r["role"] == "latency"],
            "client_latency_s": round(after[0] - turn["play_end"], 2) if after else None,
            "cut_off": bool(early) and not interrupt_at,
            # VAD/smart-turn chốt lượt giữa chừng câu hỏi -> STT ra nhiều lượt user.
            "split": sum(r["role"] == "user" for r in recs) > 1 and not interrupt_at,
            "stop_after_interrupt_s": stop_after_interrupt,
        })
    return out


def main() -> None:
    run = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    records = read_transcript(Path(sys.argv[2]))
    rows = turns_with_records(run, records)
    for i, r in enumerate(rows, 1):
        print(json.dumps({"#": i, **r}, ensure_ascii=False))
    first = [r["latency_s"][-1] for r in rows if r["latency_s"]]
    client = [r["client_latency_s"] for r in rows if r["client_latency_s"] is not None]
    fmt = lambda s: {k: round(v, 2) for k, v in s.items()}  # noqa: E731
    print("observer latency:", fmt(summarize(first)))
    print("client latency:  ", fmt(summarize(client)))
    print("cut-offs:", sum(r["cut_off"] for r in rows),
          "| split turns:", sum(r["split"] for r in rows),
          "| no tool call:", sum(not r["tools"] for r in rows))


if __name__ == "__main__":
    main()
