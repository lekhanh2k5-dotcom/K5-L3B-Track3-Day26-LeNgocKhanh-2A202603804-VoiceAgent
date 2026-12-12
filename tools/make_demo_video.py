"""Dựng video demo (MP4) từ một phiên thật do ``synthetic_caller.py --record`` ghi lại.

Đầu vào đều là log thật của phiên: file timeline ``logs/synthetic-<label>-*.json`` (sự kiện
RTVI theo đồng hồ client), file WAV trộn giọng hỏi + giọng bot, và transcript JSONL của server
(câu STT nghe được, lần gọi tool, latency). Script chỉ vẽ phụ đề lên đúng thời điểm, không
sinh hay sửa nội dung nào.

    python -X utf8 tools/make_demo_video.py logs/synthetic-demo-161641.json \
        logs/transcript-91195081.jsonl -o logs/demo.mp4
"""

from __future__ import annotations

import argparse
import json
import wave
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

import numpy as np

W, H = 1280, 720
FPS = 10
BG = (17, 24, 39)
PANEL = (31, 41, 55)
TEXT = (229, 231, 235)
MUTED = (156, 163, 175)
USER = (37, 99, 235)
BOT = (55, 65, 81)
ACCENT = (16, 185, 129)
WARN = (245, 158, 11)
FONT_DIR = Path("C:/Windows/Fonts")


@dataclass
class Item:
    """Một thứ hiện lên màn hình từ thời điểm ``t`` (giây kể từ đầu file WAV)."""

    t: float
    kind: str  # user | bot | tool | latency | label
    text: str
    extra: str = ""


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


Span = tuple[float, float, str]


def build_items(run: dict, records: list[dict]) -> tuple[list[Item], list[Span]]:
    """Ghép timeline client với transcript server thành danh sách phụ đề và các khoảng nói."""
    t0 = run["record"]["t0"]
    items: list[Item] = []

    events = run["events"]
    bot_starts = [e["t"] for e in events if e["type"] == "bot-started-speaking"]
    answers = [r for r in records if r["role"] == "assistant" and not r.get("greeting")]
    for t, rec in zip(bot_starts, answers, strict=False):
        extra = "interrupted" if rec.get("interrupted") else ""
        items.append(Item(t - t0, "bot", rec["text"], extra))

    for e in events:
        if e["type"] == "user-transcription":
            items.append(Item(e["t"] - t0, "user", e["text"]))

    for r in records:
        if r["role"] == "tool":
            hit = r.get("top_question") if r.get("found") else "không có kết quả"
            score = r.get("top_score")
            extra = f"{hit}  (score {score:.2f})" if score is not None else str(hit)
            items.append(Item(r["ts"] - t0, "tool", r["text"], extra))
        elif r["role"] == "latency":
            items.append(Item(r["ts"] - t0, "latency", f"{r['latency_s']:.2f}s"))

    labels = {c["question"]: c.get("label", "") for c in run.get("cases", [])}
    for turn in run["turns"]:
        label = labels.get(turn["question"], "")
        if label:
            items.append(Item(turn["play_start"] - t0 - 0.5, "label", label))

    spans: list[tuple[float, float, str]] = []
    open_at: dict[str, float] = {}
    for e in events:
        kind = e["type"]
        who = "user" if kind.startswith("user-") else "bot"
        if kind.endswith("started-speaking"):
            open_at[who] = e["t"] - t0
        elif kind.endswith("stopped-speaking") and who in open_at:
            spans.append((open_at.pop(who), e["t"] - t0, who))
    items.sort(key=lambda i: i.t)
    return items, spans


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as w:
        if w.getnchannels() != 1 or w.getsampwidth() != 2:
            raise SystemExit("WAV phải là mono 16-bit")
        rate = w.getframerate()
        audio = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    return audio, rate


def wrap(draw, text: str, font, width: int) -> list[str]:
    lines: list[str] = []
    for para in text.split("\n"):
        line = ""
        for word in para.split():
            trial = f"{line} {word}".strip()
            if draw.textlength(trial, font=font) <= width:
                line = trial
            else:
                if line:
                    lines.append(line)
                line = word
        lines.append(line)
    return lines


class Renderer:
    def __init__(self, items, spans, audio, rate, title, note):
        from PIL import ImageFont

        self.items, self.spans, self.audio, self.rate = items, spans, audio, rate
        self.title, self.note = title, note
        self.duration = audio.size / rate

        def font(name, size):
            return ImageFont.truetype(str(FONT_DIR / name), size)

        self.f_title = font("segoeuib.ttf", 30)
        self.f_note = font("segoeui.ttf", 17)
        self.f_body = font("segoeui.ttf", 21)
        self.f_small = font("segoeui.ttf", 16)
        self.f_bold = font("segoeuib.ttf", 20)
        self.f_label = font("segoeuib.ttf", 24)

    def level(self, t: float) -> float:
        a = int(t * self.rate)
        chunk = self.audio[max(0, a - self.rate // 20) : a + self.rate // 20].astype(np.float32)
        if chunk.size == 0:
            return 0.0
        return min(1.0, float(np.sqrt(np.mean(chunk**2))) / 6000)

    def frame(self, t: float):
        from PIL import Image, ImageDraw

        img = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(img)
        d.text((40, 22), self.title, font=self.f_title, fill=TEXT)
        d.text((40, 64), self.note, font=self.f_note, fill=MUTED)

        shown = [i for i in self.items if i.t <= t]
        label = next((i.text for i in reversed(shown) if i.kind == "label"), "")

        # Panel phải: kịch bản, trạng thái, tool, latency.
        px = 860
        d.rounded_rectangle((px, 100, W - 30, H - 70), radius=14, fill=PANEL)
        y = 118
        d.text((px + 20, y), "Tình huống", font=self.f_small, fill=MUTED)
        for line in wrap(d, label or "Lời chào", self.f_label, W - 30 - px - 40):
            y += 30
            d.text((px + 20, y), line, font=self.f_label, fill=WARN)
        y += 50
        speaking = [w for s, e, w in self.spans if s <= t < e]
        status = {
            "user": ("Người dùng đang nói…", USER),
            "bot": ("Bot đang nói…", ACCENT),
        }.get(speaking[-1] if speaking else "", ("Đang chờ", MUTED))
        d.text((px + 20, y), "Trạng thái", font=self.f_small, fill=MUTED)
        d.text((px + 20, y + 22), status[0], font=self.f_bold, fill=status[1])
        lv = self.level(t)
        d.rounded_rectangle((px + 20, y + 54, W - 50, y + 66), radius=6, fill=BG)
        if lv > 0.02:
            d.rounded_rectangle(
                (px + 20, y + 54, px + 20 + int((W - 70 - px) * lv), y + 66),
                radius=6,
                fill=status[1] if speaking else MUTED,
            )
        y += 96
        tool = next((i for i in reversed(shown) if i.kind == "tool"), None)
        d.text((px + 20, y), "search_knowledge (lần gần nhất)", font=self.f_small, fill=MUTED)
        y += 22
        if tool is None:
            d.text((px + 20, y), "—", font=self.f_body, fill=TEXT)
            y += 28
        else:
            for line in wrap(d, f"query: “{tool.text}”", self.f_small, W - 30 - px - 40):
                d.text((px + 20, y), line, font=self.f_small, fill=TEXT)
                y += 20
            for line in wrap(d, f"→ {tool.extra}", self.f_small, W - 30 - px - 40):
                d.text((px + 20, y), line, font=self.f_small, fill=ACCENT)
                y += 20
        y += 16
        lats = [i.text for i in shown if i.kind == "latency"]
        caption = "Latency từng lượt (VAD stop → bot nói)"
        d.text((px + 20, y), caption, font=self.f_small, fill=MUTED)
        d.text((px + 20, y + 22), "  ".join(lats) or "—", font=self.f_bold, fill=TEXT)

        # Panel trái: hội thoại, mới nhất ở dưới.
        cx0, cx1, top, bottom = 30, 840, 100, H - 70
        d.rounded_rectangle((cx0, top, cx1, bottom), radius=14, fill=PANEL)
        bubbles = []
        for i in shown:
            if i.kind not in ("user", "bot"):
                continue
            text = i.text
            if i.extra == "interrupted":
                text = "[bị người dùng ngắt lời, dừng nói ngay]"
            lines = wrap(d, text, self.f_body, 560)
            bubbles.append((i, lines))
        y = bottom - 16
        for i, lines in reversed(bubbles):
            h = 30 + 28 * len(lines)
            if y - h < top + 10:
                break
            y -= h
            width = max(d.textlength(ln, font=self.f_body) for ln in lines) + 30
            width = max(width, 150)
            if i.kind == "user":
                x1 = cx1 - 20
                x0 = x1 - width
                fill, who = USER, "Người dùng (STT nghe được)"
            else:
                x0 = cx0 + 20
                x1 = x0 + width
                fill, who = (WARN if i.extra else BOT), "Trợ giảng AI20K"
            d.text((x0 + 4, y - 6), who, font=self.f_small, fill=MUTED)
            d.rounded_rectangle((x0, y + 18, x1, y + h - 6), radius=12, fill=fill)
            for k, ln in enumerate(lines):
                d.text((x0 + 15, y + 22 + 28 * k), ln, font=self.f_body, fill=TEXT)
            y -= 8

        # Thanh tiến độ.
        d.rectangle((30, H - 40, W - 30, H - 34), fill=PANEL)
        d.rectangle((30, H - 40, 30 + int((W - 60) * t / self.duration), H - 34), fill=ACCENT)
        clock = f"{int(t // 60)}:{int(t % 60):02d}"
        d.text((W - 120, H - 32), clock, font=self.f_small, fill=MUTED)
        return img


def render(run_path: Path, transcript: Path, out: Path, title: str, note: str) -> None:
    import av

    run = json.loads(run_path.read_text(encoding="utf-8"))
    wav = run_path.parent / run["record"]["wav"]
    items, spans = build_items(run, load_jsonl(transcript))
    audio, rate = read_wav(wav)
    r = Renderer(items, spans, audio, rate, title, note)

    container = av.open(str(out), mode="w")
    vs = container.add_stream("libx264", rate=FPS)
    vs.codec_context.width, vs.codec_context.height = W, H
    vs.codec_context.pix_fmt = "yuv420p"
    vs.codec_context.options = {"crf": "23", "preset": "medium"}
    aus = container.add_stream("aac", rate=rate)
    aus.codec_context.layout = "mono"

    per_frame = rate // FPS
    n_frames = int(np.ceil(audio.size / per_frame))
    pts = 0
    for n in range(n_frames):
        frame = av.VideoFrame.from_image(r.frame(n / FPS))
        for p in vs.encode(frame):
            container.mux(p)
        chunk = audio[n * per_frame : (n + 1) * per_frame]
        af = av.AudioFrame.from_ndarray(chunk.reshape(1, -1), format="s16", layout="mono")
        af.sample_rate, af.pts, af.time_base = rate, pts, Fraction(1, rate)
        pts += chunk.size
        for p in aus.encode(af):
            container.mux(p)
    for stream in (vs, aus):
        for p in stream.encode(None):
            container.mux(p)
    container.close()
    print(f"{out} ({n_frames / FPS:.1f}s, {len(items)} phụ đề)")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("run", type=Path, help="logs/synthetic-<label>-*.json (ghi bằng --record)")
    ap.add_argument("transcript", type=Path, help="logs/transcript-<session>.jsonl")
    ap.add_argument("-o", "--out", type=Path, default=Path("logs/demo.mp4"))
    ap.add_argument("--title", default="Trợ giảng AI20K — Voice Agent Day 26 (Pipecat)")
    ap.add_argument(
        "--note",
        default="Phiên thật qua WebRTC · câu hỏi đọc bằng giọng tổng hợp (synthetic caller) · "
        "phụ đề lấy từ log STT/tool/latency của server",
    )
    args = ap.parse_args()
    render(args.run, args.transcript, args.out, args.title, args.note)


if __name__ == "__main__":
    main()
