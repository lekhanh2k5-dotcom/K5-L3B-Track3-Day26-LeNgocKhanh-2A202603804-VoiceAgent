# Đánh giá end-to-end

Hỏi bằng **giọng nói** toàn bộ câu trong `eval/questions.json` (cấu hình chốt trong
`ARCHITECTURE.md`). Lấy câu STT nghe được và câu bot trả lời từ `logs/transcript-*.jsonl`.

> 👀 Xem bài mẫu đã điền đầy đủ, có sơ đồ và biểu đồ: [`EVALUATION.example.md`](examples/EVALUATION.example.md)

## 1. Retrieval offline

Dán kết quả dòng cuối của `voice-agent eval`:

```text
Retrieval accuracy: 100% (25/25)
```

Bộ eval có 25 câu: 21 câu trong phạm vi (diễn đạt khác heading: văn nói "xài ChatGPT", "đẩy API
key lên github"; không dấu "nop muon co duoc gia han them khong", "lab xep lich hoc sinh…"; từ
khoá đặc trưng thay vì tên lab "bài benchmark tau2 bán lẻ", "fine tune Qwen 0.6B bằng LoRA") và
4 câu ngoài phạm vi (giá vàng, thời tiết, nấu phở, tỉ số bóng đá).

**Vòng lặp chỉnh heading (CP2 → CP3).** Lần chạy đầu đạt **92% (23/25)**, sai 2 câu:

| Câu hỏi | Lấy nhầm mục | Nguyên nhân | Sửa |
| --- | --- | --- | --- |
| "làm theo nhóm thì ai nộp bài" | "Nộp bài lab lên LMS như thế nào?" (0.47) | Heading cũ "Làm nhóm thì nộp bài thế nào?" ngắn, không có "ai nộp", nên mục LMS chung khớp "nộp bài" mạnh hơn | Đổi heading thành "Làm bài theo nhóm thì ai nộp bài và chia việc thế nào?" |
| "tiêu chí chấm bài voice agent" | "Day 26 Voice Agent trợ lý giọng nói làm gì?" (0.34) | Bigram "voice agent" chỉ có trong heading mục giới thiệu Day 26 | Đổi heading thành "Tiêu chí chấm điểm rubric của bài Day 26 Voice Agent là gì?" |

Sau khi sửa: **100% (25/25)**. Biên an toàn của ngưỡng `KB_MIN_SCORE=0.2`: câu trong phạm vi có
điểm thấp nhất 0.28 ("agent nhìn ảnh vẽ bounding box"), câu ngoài phạm vi có điểm cao nhất 0.16
("thời tiết Hà Nội ngày mai thế nào").

## 2. Kết quả bằng giọng nói

| # | Câu hỏi (nói) | STT nghe được | Bot trả lời (tóm tắt) | Đúng tài liệu? | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| 1 | TODO | TODO | TODO | TODO | TODO |

Thêm dòng cho đủ bộ câu hỏi.

## 3. Tổng hợp

| Chỉ số | Giá trị |
| --- | --- |
| Trả lời đúng tài liệu (trong phạm vi) | TODO / 21 |
| Từ chối đúng (ngoài phạm vi) | TODO / 4 |
| Câu bịa thông tin | TODO |
| Lỗi STT (nghe sai làm hỏng câu trả lời) | TODO |
| Latency trung bình (s) | TODO (từ `voice-agent latency`) |

## 4. Phân tích lỗi

TODO: 3 lỗi đáng chú ý nhất, nguyên nhân (STT / retrieval / prompt / TTS) và cách đã sửa
hoặc đề xuất sửa.

## 5. Bài nâng cao C — đo latency tự động

**Đã làm:** observer Pipecat [`latency.py`](../src/voice_agent/latency.py) ghi mỗi lượt một bản ghi
`{"role": "latency", "latency_s", "response_s", "vad_stop_secs"}` vào transcript, cùng bản ghi
`config` ở đầu phiên; lệnh `voice-agent latency [logs/transcript-*.jsonl]` in n, mean, p50, p90,
max theo từng phiên và tổng (tự glob nên chạy được trên PowerShell). Test:
[`tests/test_latency.py`](../tests/test_latency.py) (11 test: ghép lượt, bỏ qua câu chào, huỷ mốc
khi người dùng nói tiếp sau khi ngập ngừng, percentile, CLI, observer với frame Pipecat thật).

**Cách tính:** VAD chỉ kết luận "đã ngừng nói" sau khi im lặng đủ `stop_secs`, nên
`latency_s = (BotStartedSpeakingFrame − VADUserStoppedSpeakingFrame.timestamp) + stop_secs` —
cùng cách `UserBotLatencyObserver` có sẵn trong Pipecat 1.18 dùng. Không tính mạng WebRTC và buffer
phát của trình duyệt.

**Trước / sau:**

| | Trước | Sau |
| --- | --- | --- |
| Cách lấy latency | Bấm giờ tay hoặc cộng TTFB STT/LLM/TTS trong log terminal (bỏ sót thời gian chờ VAD, smart-turn, tool call) | Tự động mỗi lượt, lưu trong transcript cùng cấu hình |
| Số liệu phiên cấu hình chốt | TODO (bấm giờ tay 5 câu) | TODO (dán output `voice-agent latency`) |
