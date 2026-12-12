# Báo cáo nộp bài

## Người nộp

- Họ tên và MSSV (hoặc tên nhóm): Lê Ngọc Khánh — 2A202603804 (bài cá nhân)
- Lớp (L3A / L3B): L3B
- Domain đã chọn: Trợ giảng AI20K Track 3 — hỏi đáp về các bài lab Phase 2 (Day 16 đến Day 26):
  nội dung từng lab, deadline, cách nộp bài, đặt tên repo, quy định dùng AI, tiêu chí chấm.

## Video demo

Dài 1–2 phút, có đủ: một câu trả lời đúng, một câu ngoài phạm vi bị từ chối, một lần ngắt lời bot.
Đặt quyền *Bất kỳ ai có đường liên kết đều xem được*.

Link video: <dán link Google Drive vào đây>

## Khai báo sử dụng AI

| Công cụ | Dùng cho phần nào |
| --- | --- |
| Claude Code (Claude Opus 5.5) | Soạn nháp `knowledge/faq.md` từ README/SUBMISSION/RUBRIC của các repo lab Day 16–26 (mình đã đối chiếu lại nội dung), viết `eval/questions.json`, viết code + test cho STT/TTS qua OpenRouter (`compat_tts.py`, `STT_BASE_URL`, `TTS_BASE_URL`) và bài nâng cao C (đo latency tự động: `latency.py`, lệnh `voice-agent latency`), soạn khung `ARCHITECTURE.md` và `docs/EVALUATION.md` |
| Claude Code (Claude Opus 5.5) | Viết `tools/synthetic_caller.py` và `tools/summarize_run.py`, **chạy** các phiên đo CP4 (5 cấu hình × 6 câu) và CP5 (27/27 câu, chạy thành 2 phiên vì giữa chừng hết credit) bằng giọng tổng hợp qua WebRTC tới `voice-agent run`, rồi điền bảng trong `ARCHITECTURE.md` mục 4–5 và `docs/EVALUATION.md` |
| Lưu ý về số liệu | Mọi con số latency, transcript và kết quả đều lấy từ lần chạy thật của pipeline (`logs/transcript-*.jsonl`, `logs/synthetic-*.json`, log TTFB của Pipecat), không do AI tự nghĩ ra. Câu hỏi được đọc bằng **giọng tổng hợp**, không phải giọng người; cột "Đúng tài liệu?" do Claude đối chiếu với `knowledge/faq.md`, mình đã đọc lại. Video demo do mình tự quay bằng giọng thật |
