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
    T1 --> VAD["Silero VAD<br/>+ smart-turn"]
    VAD --> STT["STT qua OpenRouter<br/>openai/gpt-4o-mini-transcribe · vi"]
    STT --> LLM["LLM qua OpenRouter<br/>openai/gpt-4.1-nano"]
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
| STT | `openai/gpt-4o-mini-transcribe` qua OpenRouter | `STT_BASE_URL`, `AGENT_LANGUAGE=vi` | Rẻ hơn `gpt-4o-transcribe` 2 lần (bảng giá OpenRouter); thử 1 câu tiếng Việt chỉ tốn 0,00025 USD |
| LLM | `openai/gpt-4.1-nano` qua OpenRouter | `temperature=0.3`, `max_tokens=300` | Rẻ nhất trong các model có function calling đã xem (0,10 / 0,40 USD mỗi triệu token in/out); thử "hạn chót nộp bài là mấy giờ" thì gọi đúng `search_knowledge` |
| TTS | `microsoft/mai-voice-2.1-flash` qua OpenRouter | `TTS_BASE_URL`, `voice=vi-VN-Harper:MAI-Voice-2.1-Flash`, `speed=1.0` | Rẻ nhất trong các TTS có giọng tiếng Việt bản địa (15 USD mỗi triệu ký tự, ElevenLabs Flash 40, MiniMax Turbo 60). Các model Gemini/Qwen TTS bị OpenRouter từ chối (402) vì tài khoản còn ít credit |
| VAD / turn-taking | Silero VAD + smart-turn | `VAD_STOP_SECS`, `VAD_CONFIDENCE=0.7`, `ALLOW_INTERRUPTIONS=true` | TODO: chốt `VAD_STOP_SECS` sau thí nghiệm mục 4 |
| Knowledge base | 20 mục, từ tài liệu các repo lab Day 16–26 | `KB_TOP_K=3`, `KB_MIN_SCORE=0.2` | Với 0.2: 25/25 câu eval đúng; câu ngoài phạm vi cao nhất chỉ 0.16, câu trong phạm vi thấp nhất 0.28 (xem `docs/EVALUATION.md` mục 1) |

## 3. Grounding và an toàn

```mermaid
flowchart TD
    Q["Câu hỏi đã nhận dạng"] --> C{"Chào hỏi /<br/>cảm ơn?"}
    C -->|có| R1["Trả lời tự nhiên<br/>không gọi tool"]
    C -->|không| S["search_knowledge(query)"]
    S --> F{"found?<br/>score ≥ 0.2"}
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
- **Ngưỡng `KB_MIN_SCORE=0.2`**: giữ mặc định vì khoảng cách giữa câu ngoài phạm vi (≤ 0.16) và câu
  trong phạm vi (≥ 0.28) đủ rộng; tăng lên 0.3 sẽ làm câu "agent nhìn ảnh vẽ bounding box" (0.28)
  bị từ chối nhầm.
- **Persona** chỉ chứa giọng điệu (trợ giảng, xưng "mình"), không chứa kiến thức — kiến thức chỉ
  nằm trong `knowledge/faq.md`.
- **Log**: transcript chỉ ghi văn bản (câu STT nghe được, câu bot trả lời), cấu hình phiên và
  latency; không ghi audio, không ghi API key (bản ghi `config` được dựng từ danh sách tham số cố
  định trong `session_config_record`, không đi qua `os.environ`). `logs/` bị `.gitignore`.

## 4. Thí nghiệm tuning

Đo latency = từ lúc ngừng nói đến lúc nghe tiếng đầu tiên của bot (bấm giờ hoặc đọc TTFB
trong log). Mỗi cấu hình hỏi cùng ≥ 5 câu.

Baseline là cấu hình rẻ ở mục 2 (không chạy được `.env.example` gốc vì không có key OpenAI).
Mỗi lần chỉ đổi một thứ so với baseline.

Cách đo: mỗi cấu hình chạy một phiên `voice-agent run`, hỏi cùng 6 câu (hạn chót nộp bài; tên repo
fork; Day 22 GRPO DAPO; video demo quay gì; giá vàng hôm nay; câu dài có ngập ngừng giữa chừng
"bài lab ngày… ừm… hai mươi tư làm gì"). Latency lấy tự động bằng `voice-agent latency` (bài
nâng cao C): `latency_s = (BotStartedSpeaking − VADUserStoppedSpeaking) + VAD_STOP_SECS`.

| # | Thay đổi so với baseline | Latency TB (s) | Số lần bị cắt lời | Đúng / tổng | Nhận xét |
| --- | --- | ---: | ---: | ---: | --- |
| 0 | Baseline: nano + mini-transcribe + MAI, `VAD_STOP_SECS=0.2` | TODO | TODO | TODO | TODO |
| 1 | `VAD_STOP_SECS=0.6` | TODO | TODO | TODO | TODO |
| 2 | `TTS_MODEL=elevenlabs/eleven-flash-v2.5`, `TTS_VOICE=sarah` | TODO | TODO | TODO | TODO |
| 3 | `LLM_MODEL=openai/gpt-4.1-mini` | TODO | TODO | TODO | TODO |

Kết luận cấu hình chốt và trade-off: TODO

## 5. Failure policy

| Tình huống | Hành vi mong muốn | Đã kiểm tra? |
| --- | --- | --- |
| Câu hỏi ngoài tài liệu | Từ chối lịch sự, gợi ý chủ đề khác | TODO |
| STT nghe sai / câu mơ hồ | Hỏi lại một câu ngắn | TODO |
| Người dùng ngắt lời | Bot dừng phát ngay (`ALLOW_INTERRUPTIONS=true`), nghe câu mới; transcript ghi `interrupted=true` | TODO |
| Provider lỗi 401/429/timeout | Phát hiện trước khi demo bằng `voice-agent check --online`; key sai thì sửa `.env` | Có: một key cũ bị báo `key bị từ chối (HTTP 401)` khi chạy lệnh này, nên không chạy demo với key đó |
| Người dùng im lặng lâu | Bot chờ, không tự nói (chưa làm bài nâng cao D) | TODO |

## 6. Reproducibility

- Windows 11, Python 3.12.10, `pipecat-ai` 1.18.0 (cài bằng `pip install -e ".[dev]"`).
- Model (đều qua `https://openrouter.ai/api/v1`): STT `openai/gpt-4o-mini-transcribe`, LLM
  `openai/gpt-4.1-nano`, TTS `microsoft/mai-voice-2.1-flash` (voice `vi-VN-Harper:MAI-Voice-2.1-Flash`).
  Key OpenRouter đặt trong `OPENAI_API_KEY` (chỉ ở `.env`).
- Smoke test không cần mic (TTS → STT bằng chính service của bot): TTS ra chunk âm thanh đầu sau
  1,21 s, STT trả về sau 1,29 s, câu "Day 22 dùng RLVR để fine-tune Qwen 3.5 2B theo hai thuật toán
  GRPO và DAPO" nghe lại thành "Giây 22 … Quewen 3.52B … GRPO và DIPO": thuật ngữ tiếng Anh là
  điểm yếu cần theo dõi khi hỏi bằng giọng.
- Lệnh: `voice-agent check --online` → `voice-agent eval` → `voice-agent run` → mở
  <http://localhost:7860/client> → sau phiên chạy `voice-agent latency`.
- Mỗi transcript có bản ghi `config` ở đầu phiên, nên biết lần đo nào dùng cấu hình nào.
- Môi trường đo latency: TODO (mạng wifi/cáp, tai nghe hay loa ngoài).
