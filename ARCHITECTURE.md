# Voice Agent Architecture Record

Team cập nhật tài liệu này cùng source. Ghi quyết định kiểm chứng được (số liệu, file, lệnh),
không ghi API key. `voice-agent submission-check` fail nếu còn chữ `TODO`.

> 👀 Xem bài mẫu đã điền đầy đủ, có sơ đồ và biểu đồ: [`ARCHITECTURE.example.md`](docs/examples/ARCHITECTURE.example.md)

## 1. System overview

**Domain:** "Trợ giảng AI20K" — hỏi đáp về các bài lab Phase 2 của khoá AI20K Track 3 (Day 16 đến
Day 26). Nguồn là README, SUBMISSION, RUBRIC, RULES của các repo lab do VinUni-AI20K phát hành.
**Người dùng:** học viên Track 3 muốn hỏi nhanh bằng giọng nói khi đang làm lab: deadline, cách nộp,
đặt tên repo, quy định dùng AI, tiêu chí chấm, hoặc một lab cụ thể làm gì.
**Phạm vi:** 20 mục trong [`knowledge/faq.md`](knowledge/faq.md): 7 mục quy định chung (deadline,
nộp LMS, tên repo, làm nhóm, dùng AI, thang điểm, lộ API key), 11 mục mô tả từng lab Day 16–26,
2 mục riêng của Day 26 (video demo, rubric). **Ngoài phạm vi:** điểm số cá nhân, lịch học cụ thể,
nội dung bài giảng chi tiết, mọi chủ đề đời sống (thời tiết, giá vàng, thể thao…) → từ chối.

```mermaid
flowchart LR
    U(["🧑 Học viên"]) -->|giọng nói| T1["WebRTC<br/>localhost:7860/client"]
    T1 --> VAD["Silero VAD stop 0.6s<br/>+ smart-turn"]
    VAD --> STT["STT qua OpenRouter<br/>openai/gpt-4o-mini-transcribe · vi<br/>+ STT_PROMPT thuật ngữ"]
    STT --> LLM["LLM qua OpenRouter<br/>openai/gpt-4.1-mini"]
    LLM <-->|search_knowledge| KB[("📚 knowledge/faq.md<br/>20 mục")]
    LLM --> TTS["TTS HTTP qua OpenRouter<br/>microsoft/mai-voice-2.1-flash · vi-VN-Harper"]
    TTS --> T2["WebRTC"] -->|giọng nói| U
    LLM -.->|user / assistant| LOG[("📝 logs/transcript-*.jsonl")]
    OBS["⏱️ LatencyObserver"] -.->|config + latency mỗi lượt| LOG

    classDef io fill:#e3f2fd,stroke:#1e88e5,color:#0d47a1
    classDef ai fill:#ede7f6,stroke:#5e35b1,color:#311b92
    classDef data fill:#fff8e1,stroke:#f9a825,color:#5d4037
    class T1,T2 io
    class VAD,STT,LLM,TTS,OBS ai
    class KB,LOG data
```

Pipeline trong [`bot.py`](src/voice_agent/bot.py): `transport.input → STT → user aggregator (VAD)
→ LLM (+tool) → TTS → transport.output → assistant aggregator`. Bài nâng cao C thêm
`LatencyObserver` ([`latency.py`](src/voice_agent/latency.py)) gắn vào `PipelineWorker(observers=…)`:
nó không nằm trong luồng frame, chỉ quan sát `VADUserStoppedSpeakingFrame` và
`BotStartedSpeakingFrame` rồi ghi latency từng lượt vào transcript.

**Vì sao đi qua OpenRouter.** Mình chỉ có key OpenRouter (không có key OpenAI). LLM đã hỗ trợ sẵn
qua `LLM_BASE_URL`; mình thêm `STT_BASE_URL` và `TTS_BASE_URL` cùng kiểu
([`config.py`](src/voice_agent/config.py), [`services.py`](src/voice_agent/services.py)). STT dùng
lại `OpenAISTTService` với `base_url`. TTS thì không được: `OpenAIRealtimeTTSService` cần
WebSocket Realtime mà OpenRouter không có, còn `OpenAITTSService` (HTTP, deprecated) chỉ nhận tên
giọng của OpenAI. Vì vậy có [`compat_tts.py`](src/voice_agent/compat_tts.py): gọi
`/audio/speech` qua HTTP, stream PCM 24 kHz, gửi nguyên `TTS_VOICE`. Test:
[`tests/test_compatible_endpoints.py`](tests/test_compatible_endpoints.py).

## 2. Thành phần và cấu hình chốt

| Thành phần | Provider / model | Tham số chính | Lý do chọn |
| --- | --- | --- | --- |
| STT | `openai/gpt-4o-mini-transcribe` qua OpenRouter | `STT_BASE_URL`, `AGENT_LANGUAGE=vi`, `STT_PROMPT` (danh sách thuật ngữ) | Rẻ hơn `gpt-4o-transcribe` 2 lần; một câu tiếng Việt khoảng 0,00025 USD. Không có `STT_PROMPT` thì "GRPO/DAPO" bị nghe thành "JRPO", "Dapple", "GRPCO" (mục 4); có prompt thì nghe đúng |
| LLM | `openai/gpt-4.1-mini` qua OpenRouter | `temperature=0.3`, `max_tokens=300` | `gpt-4.1-nano` rẻ hơn 4 lần nhưng bỏ qua tool ở 4/6 câu và bịa 2 câu (cấu hình #0). `gpt-4.1-mini` gọi tool đúng, chỉ khoảng 0,001 USD mỗi lượt |
| TTS | `microsoft/mai-voice-2.1-flash` qua OpenRouter | `TTS_BASE_URL`, `voice=vi-VN-Harper:MAI-Voice-2.1-Flash`, `speed=1.0` | Rẻ nhất trong các TTS có giọng tiếng Việt bản địa (15 USD mỗi triệu ký tự, ElevenLabs Flash 40, MiniMax Turbo 60). Các model Gemini/Qwen TTS bị OpenRouter từ chối (402) vì tài khoản còn ít credit |
| VAD / turn-taking | Silero VAD + smart-turn | `VAD_STOP_SECS=0.6`, `VAD_CONFIDENCE=0.7`, `ALLOW_INTERRUPTIONS=true` | Với 0.2, câu có ngập ngừng 0,5 s bị chốt thành 2 lượt (cấu hình #0, #2, #3); 0.6 thì không (#1, #4) |
| Knowledge base | 20 mục, từ tài liệu các repo lab Day 16–26 | `KB_TOP_K=3`, `KB_MIN_SCORE=0.25` | Sau khi thêm "bài lab ngày N" vào heading, câu ngoài phạm vi cao nhất 0.21, câu trong phạm vi thấp nhất 0.27; ngưỡng 0.25 nằm giữa (26/26, xem `docs/EVALUATION.md` mục 1) |

## 3. Grounding và an toàn

```mermaid
flowchart TD
    Q["Câu hỏi đã nhận dạng"] --> C{"Chào hỏi /<br/>cảm ơn?"}
    C -->|có| R1["Trả lời tự nhiên<br/>không gọi tool"]
    C -->|không| S["search_knowledge(query)"]
    S --> F{"found?<br/>score ≥ 0.25"}
    F -->|true| R2["Trả lời ≤ 3 câu<br/>chỉ từ results"]
    F -->|false| R3["'Xin lỗi, mình chưa có thông tin<br/>này trong tài liệu' + gợi ý"]

    classDef ok fill:#e8f5e9,stroke:#43a047,color:#1b5e20
    classDef no fill:#ffebee,stroke:#e53935,color:#b71c1c
    classDef gate fill:#fff3e0,stroke:#fb8c00,color:#e65100
    class R1,R2 ok
    class R3 no
    class C,F gate
```

- **System prompt** ([`prompts.py`](src/voice_agent/prompts.py)) bắt buộc: luôn trả lời tiếng Việt;
  không markdown/emoji vì câu trả lời được đọc thành tiếng; tối đa 3 câu ngắn; mọi câu hỏi kiến
  thức PHẢI gọi `search_knowledge` trước và chỉ dùng kết quả tool; `found=false` thì nói câu từ
  chối cố định rồi gợi ý hỏi chủ đề khác; câu mơ hồ thì hỏi lại.
- **Tool** ([`tools.py`](src/voice_agent/tools.py)): khi không có mục nào đạt `KB_MIN_SCORE`, tool
  trả `found=false` và `results=[]`, nên LLM không có dữ liệu nào để "dựa vào" mà bịa.
- **Ngưỡng `KB_MIN_SCORE=0.25`**: bản KB đầu có khoảng cách rộng (ngoài phạm vi ≤ 0.16, trong phạm
  vi ≥ 0.28) nên 0.2 là đủ. Sau khi thêm "bài lab ngày N" vào 11 heading (để câu nói "bài lab ngày
  24" tìm đúng Day 24), chữ "ngày" xuất hiện nhiều nên "thời tiết Hà Nội ngày mai" lên 0.21. Đo lại:
  0.2 → 96%, **0.25 → 100%**, 0.3 → 96% (câu "agent nhìn ảnh vẽ bounding box" 0.27 bị từ chối
  nhầm). Biên còn hẹp (0.21 / 0.27), là rủi ro khi thêm mục mới.
- **Model LLM quyết định grounding**: cùng prompt, `gpt-4.1-nano` thường trả lời luôn không gọi
  tool, có lúc bịa ("đặt tên repo theo tên bài lab hoặc tên dự án"). Vì vậy cấu hình chốt dùng
  `gpt-4.1-mini` (mục 4).
- **Mỗi lần gọi tool được ghi vào transcript** (`role: "tool"`: query, found, mục top, điểm) để
  kiểm chứng câu trả lời dựa vào mục nào.
- **Persona** chỉ chứa giọng điệu (trợ giảng, xưng "mình"), không chứa kiến thức — kiến thức chỉ
  nằm trong `knowledge/faq.md`.
- **Log**: transcript chỉ ghi văn bản (câu STT nghe được, câu bot trả lời), cấu hình phiên và
  latency; không ghi audio, không ghi API key (bản ghi `config` được dựng từ danh sách tham số cố
  định trong `session_config_record`, không đi qua `os.environ`). `logs/` bị `.gitignore`.

## 4. Thí nghiệm tuning

Đo latency = từ lúc ngừng nói đến lúc nghe tiếng đầu tiên của bot (bấm giờ hoặc đọc TTFB
trong log). Mỗi cấu hình hỏi cùng ≥ 5 câu.

**Cách đo (đọc kỹ):** câu hỏi được **đọc bằng giọng tổng hợp** chứ không phải giọng người. Script
[`tools/synthetic_caller.py`](tools/synthetic_caller.py) tạo âm thanh câu hỏi bằng TTS
(`mai-voice-2.1-flash`, giọng nam `vi-VN-Grant`, khác giọng bot) rồi phát vào track micro của một
client WebRTC (aiortc) kết nối tới `voice-agent run` y như trình duyệt. Mọi thứ phía bot là pipeline
thật: VAD, STT, LLM, tool, TTS, transcript, observer latency. Giới hạn: giọng tổng hợp rõ hơn giọng
người, không có tiếng vọng từ loa, chạy trên localhost.

Mỗi cấu hình là một phiên, hỏi cùng 6 câu ([`eval/tuning_questions.json`](eval/tuning_questions.json)):
hạn chót nộp bài; tên repo fork; GRPO với DAPO; video demo quay gì; giá vàng (ngoài phạm vi); và
"bài lab ngày ‖ hai mươi tư làm gì" có **khoảng ngập ngừng 0,5 s** giữa chừng. Baseline là cấu hình
rẻ nhất (không chạy được `.env.example` gốc vì không có key OpenAI); #1–#3 mỗi lần đổi đúng một
tham số so với baseline. Latency từ observer của bài nâng cao C (`voice-agent latency`):
`latency_s = (BotStartedSpeaking − VADUserStoppedSpeaking) + VAD_STOP_SECS`. Bảng từng lượt:
`python tools/summarize_run.py logs/synthetic-<cấu hình>-*.json logs/transcript-<id>.jsonl`.
"Bị cắt lời" = câu hỏi bị chốt lượt giữa chừng (STT ra 2 lượt user cho một câu). "Đúng" = trả lời
khớp mục trong `faq.md`, hoặc từ chối với câu ngoài phạm vi.

| # | Thay đổi so với baseline | Latency TB (s) | Số lần bị cắt lời | Đúng / tổng | Nhận xét |
| --- | --- | ---: | ---: | ---: | --- |
| 0 | Baseline: LLM `gpt-4.1-nano`, STT `gpt-4o-mini-transcribe`, TTS MAI, `VAD_STOP_SECS=0.2` | 4.66 (p90 7.92) | 1 | 2 / 6 | 4/6 câu **không gọi tool**; bịa 2 câu (tên repo "theo tên bài lab hoặc tên dự án", video "trình diễn cách sử dụng dự án"). STT nghe "DAPO" thành "Dapple" |
| 1 | `VAD_STOP_SECS=0.6` | 4.98 (p90 6.25) | 0 | 2 / 6 | Câu ngập ngừng không còn bị tách. LLM vẫn là nano: 5/6 không gọi tool, từ chối nhầm 3 câu có trong tài liệu |
| 2 | `TTS_MODEL=elevenlabs/eleven-flash-v2.5`, `TTS_VOICE=sarah` | **4.34** (p90 7.15) | 1 | 2 / 6 | TTFB TTS trung bình 0,90 s so với 1,46 s của MAI (log `TTFB`), nhanh nhất; giá gấp 2,7 lần. Lỗi grounding y như #0 |
| 3 | `LLM_MODEL=openai/gpt-4.1-mini` | 5.87 (p90 7.53) | 1 | 4 / 6 | Gọi tool 5/6 câu, không bịa. Sai: "GRPCO/Dapple" do STT; "bài lab ngày 24" ra mục deadline (heading lab không có chữ "bài lab ngày") |
| 4 | **Chốt:** #3 + `VAD_STOP_SECS=0.6` + `STT_PROMPT` + heading "bài lab ngày N" + `KB_MIN_SCORE=0.25` | 6.43 (p90 8.05) | 0 | **6 / 6** | STT nghe đúng GRPO/DAPO; câu ngập ngừng trả lời đúng Day 24 |

Phân rã latency cấu hình #4 (trung bình TTFB trong log Pipecat): STT 2,07 s (STT không streaming:
chờ hết lượt mới gửi cả đoạn audio) + LLM 1,17 s × 2 lần gọi (gọi tool, rồi trả lời) + TTS 1,50 s
+ chờ VAD 0,6 s ≈ 6,5 s, khớp 6,43 s đo được. Hai số đo latency độc lập khớp nhau: observer phía bot
6,43 s và đồng hồ phía client (`bot-started-speaking` trừ lúc phát xong câu hỏi) 6,16 s; chênh khoảng
0,27 s vì observer cộng cả `VAD_STOP_SECS`, còn tiếng thật thường tắt trước khi hết file âm thanh.

Kết luận cấu hình chốt và trade-off: chọn **#4** vì đúng 6/6, không bịa, không bị cắt lời. Đổi lại
latency tăng từ 4,7 lên 6,4 s: khoảng +0,4 s do VAD 0.6, còn lại do `gpt-4.1-mini` chậm hơn nano
và STT. Với một trợ giảng hỏi đáp quy định, câu trả lời sai hoặc bịa nguy hiểm hơn chờ thêm 1,7 s.
Muốn nhanh hơn mà vẫn rẻ: đổi TTS sang ElevenLabs Flash (#2, nhanh hơn khoảng 0,6 s ở TTFB) hoặc
dùng STT streaming (Deepgram) để bỏ phần chờ khoảng 2 s của STT; cả hai cần thêm tiền hoặc key
mới nên chưa dùng.

## 5. Failure policy

| Tình huống | Hành vi mong muốn | Đã kiểm tra? |
| --- | --- | --- |
| Câu hỏi ngoài tài liệu | Từ chối lịch sự, gợi ý chủ đề khác | Có: 4/4 câu ngoài phạm vi của bộ eval (giá vàng, thời tiết, nấu phở, bóng đá) bị từ chối và gợi ý hỏi về khoá AI20K, cộng 5/5 lần "giá vàng" ở các phiên tuning (`docs/EVALUATION.md` mục 2) |
| STT nghe sai / câu mơ hồ | Hỏi lại một câu ngắn | Có: câu 13 ("bài bên Marc tàu hai bán lẻ") và 14 ("Filenchu quen không") bot hỏi lại, không bịa |
| Người dùng ngắt lời | Bot dừng phát ngay (`ALLOW_INTERRUPTIONS=true`), nghe câu mới; transcript ghi `interrupted=true` | Có (câu 27, `eval/interrupt_case.json`): bot dừng 0,83 s sau khi người dùng chen vào và trả lời đúng câu mới. Phát hiện câu trả lời bị ngắt không được ghi vào transcript (nội dung rỗng nên bị bỏ qua); đã sửa `bot.py`, chạy lại ra `interrupted: true`, dừng sau 0,84 s |
| Provider lỗi 401/402/429/timeout | Phát hiện trước khi demo bằng `voice-agent check --online`; key sai thì sửa `.env` | Có, 2 lần: (1) key OpenRouter đặt nhầm vào endpoint OpenAI bị `check --online` báo HTTP 401. (2) Hết credit giữa phiên đánh giá: STT trả `402`, Pipecat coi là lỗi không fatal, **bot im lặng, người dùng không được báo gì**. Đề xuất: khi gặp `ErrorFrame` từ STT/TTS thì phát một câu cố định "Hệ thống đang gặp sự cố, bạn thử lại sau" |
| Người dùng im lặng lâu | Bot chờ, không tự nói (chưa làm bài nâng cao D) | Chưa kiểm tra riêng; khoảng lặng 1–3 s giữa các câu trong phiên đánh giá không làm bot tự nói |

## 6. Reproducibility

- Windows 11, Python 3.12.10, `pipecat-ai` 1.18.0 (cài bằng `pip install -e ".[dev]"`).
- Model (đều qua `https://openrouter.ai/api/v1`): STT `openai/gpt-4o-mini-transcribe` (+ `STT_PROMPT`), LLM
  `openai/gpt-4.1-mini`, TTS `microsoft/mai-voice-2.1-flash` (voice `vi-VN-Harper:MAI-Voice-2.1-Flash`).
  Key OpenRouter đặt trong `OPENAI_API_KEY` (chỉ ở `.env`).
- Smoke test không cần mic (TTS → STT bằng chính service của bot): TTS ra chunk âm thanh đầu sau
  1,21 s, STT trả về sau 1,29 s, câu "Day 22 dùng RLVR để fine-tune Qwen 3.5 2B theo hai thuật toán
  GRPO và DAPO" nghe lại thành "Giây 22 … Quewen 3.52B … GRPO và DIPO": thuật ngữ tiếng Anh là
  điểm yếu cần theo dõi khi hỏi bằng giọng.
- Lệnh: `voice-agent check --online` → `voice-agent eval` → `voice-agent run` → mở
  <http://localhost:7860/client> → sau phiên chạy `voice-agent latency`.
- Mỗi transcript có bản ghi `config` ở đầu phiên, nên biết lần đo nào dùng cấu hình nào.
- Môi trường đo latency: laptop Windows 11, server và client tổng hợp cùng chạy trên localhost; mạng
  ra Internet là mạng của máy lúc đo (không đo băng thông riêng), mọi lần gọi đi tới OpenRouter. Không có tai nghe/loa vì âm thanh đi thẳng vào
  track WebRTC. Tổng chi phí cho mọi lần đo (5 cấu hình + bộ đánh giá đầy đủ) xem `docs/EVALUATION.md`.
- Tái lập một lần đo: `voice-agent run` ở một cửa sổ, cửa sổ khác chạy
  `python tools/synthetic_caller.py eval/tuning_questions.json --label thu`, rồi chạy
  `voice-agent latency` và `python tools/summarize_run.py …`.
