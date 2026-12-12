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
| — | Số liệu latency, transcript và kết quả đánh giá bằng giọng nói là do mình chạy thật và lấy từ `logs/`, không do AI tạo |
