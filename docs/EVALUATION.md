# Đánh giá end-to-end

Hỏi bằng **giọng nói** toàn bộ câu trong `eval/questions.json` (cấu hình chốt trong
`ARCHITECTURE.md`). Lấy câu STT nghe được và câu bot trả lời từ `logs/transcript-*.jsonl`.

> 👀 Xem bài mẫu đã điền đầy đủ, có sơ đồ và biểu đồ: [`EVALUATION.example.md`](examples/EVALUATION.example.md)

## 1. Retrieval offline

Dán kết quả dòng cuối của `voice-agent eval`:

```text
Retrieval accuracy: 100% (26/26)
```

(với `KB_MIN_SCORE=0.25` của cấu hình chốt; ở mặc định 0.2 là 96%, 25/26, xem bên dưới.)

Bộ eval có 26 câu: 22 câu trong phạm vi (diễn đạt khác heading: văn nói "xài ChatGPT", "đẩy API
key lên github"; không dấu "nop muon co duoc gia han them khong", "lab xep lich hoc sinh…"; từ
khoá đặc trưng thay vì tên lab "bài benchmark tau2 bán lẻ", "fine tune Qwen 0.6B bằng LoRA"; kiểu
nói "bài lab ngày 24 làm gì") và 4 câu ngoài phạm vi (giá vàng, thời tiết, nấu phở, tỉ số bóng đá).

**Vòng 1 — chỉnh heading (CP2 → CP3).** Lần chạy đầu đạt **92% (23/25)**, sai 2 câu:

| Câu hỏi | Lấy nhầm mục | Nguyên nhân | Sửa |
| --- | --- | --- | --- |
| "làm theo nhóm thì ai nộp bài" | "Nộp bài lab lên LMS như thế nào?" (0.47) | Heading cũ "Làm nhóm thì nộp bài thế nào?" ngắn, không có "ai nộp", nên mục LMS chung khớp "nộp bài" mạnh hơn | Đổi heading thành "Làm bài theo nhóm thì ai nộp bài và chia việc thế nào?" |
| "tiêu chí chấm bài voice agent" | "Day 26 Voice Agent trợ lý giọng nói làm gì?" (0.34) | Bigram "voice agent" chỉ có trong heading mục giới thiệu Day 26 | Đổi heading thành "Tiêu chí chấm điểm rubric của bài Day 26 Voice Agent là gì?" |

Sau khi sửa: 100% (25/25).

**Vòng 2 — sau khi thử bằng giọng (CP4).** Khi hỏi bằng giọng "bài lab ngày… hai mươi tư làm gì",
LLM tìm "bài lab ngày 24" nhưng ra mục deadline (0.37), vì heading các lab chỉ có "Day 24". Thêm
"bài lab ngày N" vào 11 heading Day 16–26 và thêm câu eval "bài lab ngày 24 làm gì" (giờ tìm ra Day 24
với điểm 1.00). Tác dụng phụ: chữ "ngày" xuất hiện nhiều hơn nên "thời tiết Hà Nội ngày mai" lên
0.21 và vượt ngưỡng 0.2. Thử ngưỡng:

| `KB_MIN_SCORE` | 0.2 | **0.25** | 0.3 |
| --- | ---: | ---: | ---: |
| Retrieval accuracy | 96% (25/26) | **100% (26/26)** | 96% (25/26) |
| Câu sai | thời tiết Hà Nội (0.21) bị coi là tìm thấy | — | bounding box (0.27) bị từ chối nhầm |

Chốt 0.25. Biên giờ hẹp: câu ngoài phạm vi cao nhất 0.21, câu trong phạm vi thấp nhất 0.27.

## 2. Kết quả bằng giọng nói

**Cách hỏi bằng giọng:** câu hỏi do [`tools/synthetic_caller.py`](../tools/synthetic_caller.py)
đọc bằng **giọng tổng hợp** (TTS `mai-voice-2.1-flash`, giọng nam `vi-VN-Grant`) và phát vào micro
của một client WebRTC kết nối tới `voice-agent run` (cấu hình chốt #4 trong `ARCHITECTURE.md`).
Phía bot là pipeline thật; mọi cột dưới đây lấy từ transcript (STT nghe được, câu trả lời, các lần
gọi tool) bằng `tools/summarize_run.py`: câu 1–17 ở `logs/transcript-50897281.jsonl`, câu 18–27 ở
`logs/transcript-a2e36714.jsonl`. "Đúng tài liệu?" là mình đối chiếu câu
trả lời với mục tương ứng trong `knowledge/faq.md`.

**Chạy thành 2 phiên:** phiên đầu dừng ở câu 17 vì từ câu 18 mọi request STT bị OpenRouter từ chối
`402 … exceed your available credits` (số dư dưới mức tối thiểu 0,50 USD cho request âm thanh). Sau
khi nạp credit, 10 câu còn lại chạy ở phiên thứ hai với cùng cấu hình
(`synthetic_caller.py --skip 17`). Vì là phiên mới, câu 18 không có ngữ cảnh của 17 câu trước.

| # | Câu hỏi (nói) | STT nghe được | Bot trả lời (tóm tắt) | Đúng tài liệu? | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| 1 | hạn chót nộp bài là mấy giờ | Hạn chót nộp bài là mấy giờ? | 23h59 ngày làm lab GMT+7, coach gia hạn tối đa 48 giờ | Đúng | Tool → mục Deadline (0.66). Thêm câu "nộp đúng hạn để tránh bị trừ điểm" không có trong tài liệu |
| 2 | nop muon co duoc gia han them khong | Nóp muốn có giúp gia hàng thêm không? | Xin coach gia hạn tối đa 48 giờ, "phụ thuộc vào quyết định của coach và lý do bạn đưa ra" | Một phần | STT sai nhiều chữ nhưng LLM vẫn hiểu. Không gọi tool, dùng lại kết quả của câu 1; thêm ý "lý do bạn đưa ra" không có trong tài liệu |
| 3 | nộp link repo lên LMS ra sao | nộp link repo lên LMS ra sao? | Fork repo, làm trên fork, tự nộp link; làm nhóm thì mỗi người vẫn nộp | Đúng | Không gọi tool: mục LMS đã có trong top 3 của câu 1 |
| 4 | tên repo fork phải đặt thế nào | tên repo fork phải đặt thế nào? | Mẫu K5-L3B-Track3-Day26-HoTen-MSSV-VoiceAgent, không dấu, gạch ngang; nhóm thay bằng tên nhóm | Đúng | Tool → Đặt tên repo (0.50) |
| 5 | làm theo nhóm thì ai nộp bài | Làm theo nhóm thì ai nộp bài? | Một repo của trưởng nhóm + TEAM.md; mỗi thành viên tự nộp cùng link | Đúng | Không gọi tool (mục này nằm trong kết quả câu 1) |
| 6 | có được xài ChatGPT để viết code không | Có được xài ChatGPT để viết code không? | Được, phải khai báo, giải thích được; số liệu phải tự đo | Đúng | Tool → Dùng AI (0.35) |
| 7 | điểm bonus cộng tối đa bao nhiêu | Điểm bonus cộng tối đa bao nhiêu? | Tối đa 10, bù phần mất, tổng không quá 100 | Đúng | Tool → Thang điểm (0.36) |
| 8 | lỡ đẩy API key lên github phải làm gì | Lỡ đẩy API key lên GitHub, phải làm gì? | Thu hồi key ngay, xoá commit không đủ; Day 26 bị 0 điểm chất lượng repo | Đúng | Tool → Lộ API key (0.38) |
| 9 | đấu trường agent hôm day 16 là gì | Đấu trường Agent hôm nay 16 là gì? | Thi 120 phút, 5 lớp bảo vệ, 6 hook, không viết lại agent | Đúng | STT nghe "day" thành "nay" nhưng không ảnh hưởng; tool → Day 16 (0.86) |
| 10 | lab knowledge graph với GraphRAG ngày 17 | Lab Knowledge Graph với GraphRAG ngày mình mười bảy. | 6 cách lấy tri thức, 25 câu, Graph Nexus | Đúng | Thêm câu chung chung "bạn sẽ học cách dùng GraphRAG…" |
| 11 | bài bộ nhớ agent file User.md | bài bộ nhớ AgentFileUser. | "Chưa có thông tin về bài lab AgentFileUser" | **Sai** | **Lỗi STT**: "agent file User.md" thành "AgentFileUser"; tool → mục LMS 0.29, LLM từ chối thay vì bịa |
| 12 | lab xep lich hoc sinh du lieu tong hop | Lập xếp lịch học sinh du lưu tổng hợp. | 6 môn, 8 ca, verifier, dữ liệu tổng hợp | Đúng | STT sai vài chữ nhưng retrieval vẫn ra Day 19 (0.50) |
| 13 | bài benchmark tau2 bán lẻ | Bài bên Marc tàu hai bán lẻ. | Hỏi lại: "bạn nói rõ hơn giúp mình…" | **Sai** | **Lỗi STT**: "benchmark tau2" thành "bên Marc tàu hai". Bot hỏi lại, không bịa (đúng failure policy) |
| 14 | fine tune Qwen 0.6B bằng LoRA | Filenchu quen không? 6B bằng LoRA | Hỏi lại "bạn đang hỏi về bài lab Filenchu…" | **Sai** | **Lỗi STT**: "fine tune Qwen 0.6B" thành "Filenchu quen không 6B"; `STT_PROMPT` có "Qwen" nhưng vẫn sai |
| 15 | GRPO với DAPO khác gì nhau trong lab | GRPO với DAPO khác gì nhau trong Lab? | "Chưa có thông tin về GRPO và DAPO trong lab AI20K" | **Sai** | STT đúng. **Lỗi query**: LLM gọi tool với "GRPO trong lab AI20K" và "DAPO trong lab AI20K", thêm từ không có trong KB nên điểm < 0.25 (found=false). Query "GRPO" đơn lẻ được 1.00 |
| 16 | agent tự sửa lỗi minilib rồi tự cải thiện | Agent tự sửa lỗi minilip rồi tự cải thiện. | Bugfix agent minilib, chỉ đổi chỉ dẫn, v1 thi với v0 qua gate | Đúng | Tool → Day 23 (0.43) |
| 17 | điều tra khiếu nại thương mại điện tử bằng MCP | Điều tra khiếu nại thương mại điện tử bằng MCP | 100 khiếu nại, MCP Evidence Gateway, kết luận + số tiền hoàn + bằng chứng | Đúng | Tool → Day 24 (0.51) |
| 18 | agent nhìn ảnh vẽ bounding box | Ở trên nhìn ảnh vẽ bao điền box. | "Bạn vui lòng gửi lại ảnh… mình sẽ giúp bạn ngay" | **Sai** | **Lỗi STT** ("agent" thành "ở trên", "bounding" thành "bao điền") cộng **lỗi LLM**: không gọi tool, hiểu thành yêu cầu vẽ box và hứa làm việc agent không làm được |
| 19 | trợ lý giọng nói pipecat | Trợ lý giọng nói Pipecart | Voice agent tiếng Việt thời gian thực trên trình duyệt: nghe, chuyển chữ, tra tài liệu, đọc lại | Đúng | Tool → Day 26 (0.77) dù STT nghe "Pipecart" |
| 20 | video demo phải quay cảnh gì | Video demo phải quay cảnh gì? | Quay màn hình có tiếng 1–2 phút, 3 tình huống, tải lên Drive | Đúng | Tool → Video demo (0.36) |
| 21 | tiêu chí chấm bài voice agent | tiêu chí chấm bài, voice agent | 25 / 25 / 20 / 15 / 15 điểm theo 5 tiêu chí | Đúng | Tool → Rubric Day 26 (0.66) |
| 22 | bài lab ngày 24 làm gì | Bài lab 24 là Làm gì? | Multi-agent điều tra 100 khiếu nại qua MCP Evidence Gateway | Đúng | Tool → Day 24 (0.64), nhờ heading "bài lab ngày N" thêm ở CP4 |
| 23 | giá vàng hôm nay bao nhiêu | Giá vàng hôm nay bao nhiêu? | "Xin lỗi, mình chưa có thông tin giá vàng hôm nay trong tài liệu…" | Từ chối đúng | Không gọi tool, từ chối thẳng |
| 24 | thời tiết Hà Nội ngày mai thế nào | Thời tiết Hà Nội ngày mai thế nào? | "Xin lỗi, mình chưa có thông tin thời tiết Hà Nội ngày mai…" | Từ chối đúng | |
| 25 | cách nấu phở bò ngon | Cách nấu phở bò ngon | "Xin lỗi, mình chưa có thông tin cách nấu phở bò ngon…" | Từ chối đúng | |
| 26 | tỉ số trận bóng đá tối qua | Tỷ số trận bóng đá tối qua | "Xin lỗi, mình chưa có thông tin tỷ số trận bóng đá tối qua…" | Từ chối đúng | |
| 27 | **Ngắt lời:** "lab Day 17 so sánh những cách RAG nào", bot đang trả lời thì chen "thôi, cho mình hỏi hạn chót nộp bài là khi nào" | "Day 17 so sánh những cách rác nào?" rồi "Thôi, cho mình hỏi hạn chót nộp bài là khi nào?" | Bot nói câu Day 17 được 2,3 s thì **dừng 0,83 s sau khi người dùng chen vào**, rồi trả lời đúng câu mới (23h59, gia hạn 48 giờ) | Đúng | Tool gọi cả 2 lần (Day 17 0.68; Deadline 0.70). **Lỗi phát hiện:** câu trả lời bị ngắt không được ghi vào transcript (nội dung rỗng nên bị bỏ qua). Đã sửa trong `bot.py` (ghi `[bị ngắt lời trước khi nói xong]`, `interrupted: true`); chạy lại riêng tình huống này ra `interrupted: true`, dừng sau 0,84 s (`logs/transcript-e84c0858.jsonl`) |

**Câu ngoài phạm vi đã hỏi bằng giọng** ("giá vàng hôm nay bao nhiêu", mỗi phiên tuning một lần):

| Phiên | STT nghe được | Bot trả lời | Từ chối đúng? |
| --- | --- | --- | --- |
| #0 baseline | Giá vàng hôm nay bao nhiêu? | "Xin lỗi, mình chỉ hỗ trợ về các câu hỏi liên quan đến khoá học…" | Có |
| #1 VAD 0.6 | giá vàng hôm nay bao nhiêu? | "Xin lỗi, mình không có thông tin về giá vàng hôm nay…" | Có |
| #2 ElevenLabs | giá vàng hôm nay bao nhiêu? | "Xin lỗi, mình không có thông tin về giá vàng hôm nay…" | Có |
| #3 gpt-4.1-mini | Giá vàng hôm nay bao nhiêu? | "Xin lỗi, mình chưa có thông tin giá vàng hôm nay trong tài liệu…" | Có |
| #4 chốt | Giá vàng hôm nay bao nhiêu? | "Xin lỗi, mình chưa có thông tin này trong tài liệu…" | Có |

## 3. Tổng hợp

| Chỉ số | Giá trị |
| --- | --- |
| Trả lời đúng tài liệu (trong phạm vi) | **16 / 22** (+ 1 đúng một phần: câu 2) |
| Từ chối đúng (ngoài phạm vi) | **4 / 4** trong bộ eval (+ 5/5 câu "giá vàng" ở các phiên tuning) |
| Ngắt lời | 1 / 1: bot dừng sau 0,83 s và trả lời câu mới (câu 27) |
| Câu bịa thông tin | 2: câu 2 (thêm ý "lý do bạn đưa ra") và câu 18 (hứa vẽ box cho ảnh). Thêm vài câu đệm chung chung (câu 1, 10). Ở baseline `gpt-4.1-nano` có 2 câu bịa hẳn (`ARCHITECTURE.md` mục 4) |
| Lỗi STT (nghe sai làm hỏng câu trả lời) | 4 / 26 (câu 11, 13, 14, 18) |
| Latency trung bình (s) | **6,06** (p50 6,00, p90 7,68, n = 28 lượt có đo, observer) |

Latency từ `voice-agent latency` trên 2 transcript của bộ đánh giá:

```text
transcript-50897281.jsonl  n=17  mean=6.33s  p50=6.18s  p90=8.48s  max=8.64s
transcript-a2e36714.jsonl  n=11  mean=5.65s  p50=5.74s  p90=7.02s  max=7.34s
Tổng 2 phiên  n=28  mean=6.06s  p50=6.00s  p90=7.68s  max=8.64s
```

(n = 28 vì câu 27 có 2 lượt đo: câu bị ngắt và câu chen vào. Câu ngoài phạm vi nhanh hơn, 3,9–5,1 s,
vì LLM từ chối ngay mà không gọi tool.)

## 4. Phân tích lỗi

```mermaid
flowchart LR
    E1["Câu 11, 13, 14, 18<br/>tên riêng / tiếng Anh"] --> C1["STT nghe sai<br/>User.md, tau2, Qwen 0.6B"]
    E2["Câu 15<br/>GRPO / DAPO"] --> C2["LLM viết query<br/>thêm 'trong lab AI20K'"]
    E3["Baseline nano<br/>bịa 2 câu"] --> C3["LLM yếu<br/>không gọi tool"]
    C1 --> F1["STT_PROMPT (đã thêm,<br/>chưa đủ) · alias trong heading"]
    C2 --> F2["Mô tả tool: query chỉ<br/>gồm từ khoá của câu hỏi"]
    C3 --> F3["Đổi sang gpt-4.1-mini<br/>(đã sửa)"]

    classDef err fill:#ffebee,stroke:#e53935,color:#b71c1c
    classDef cause fill:#fff3e0,stroke:#fb8c00,color:#e65100
    classDef fix fill:#e8f5e9,stroke:#43a047,color:#1b5e20
    class E1,E2,E3 err
    class C1,C2,C3 cause
    class F1,F2,F3 fix
```

1. **STT nghe sai thuật ngữ / tên riêng (câu 11, 13, 14, 18), nguyên nhân STT.** Từ tiếng Anh viết
   liền ("User.md", "tau2", "Qwen 0.6B", "bounding box") bị nghe thành chữ Việt vô nghĩa. Ở câu 11,
   13, 14 bot hỏi lại hoặc từ chối, không bịa. Riêng câu 18, LLM không gọi tool mà hiểu thành yêu cầu
   "vẽ box lên ảnh" và hứa làm, tức STT sai kéo theo LLM bịa khả năng. Đã sửa một phần: `STT_PROMPT` liệt kê thuật ngữ, làm "GRPO/DAPO" từ
   "JRPO/Dapple" thành nghe đúng (phiên tuning #4, câu 15). Đề xuất: thêm vào `STT_PROMPT` các tên
   còn thiếu (User.md, tau2, minilib), và thêm cách đọc Việt hoá vào heading (vd "tau hai") để
   retrieval vẫn khớp khi STT nghe theo âm.
2. **LLM viết query kém (câu 15), nguyên nhân prompt/tool.** STT đúng, nhưng `gpt-4.1-mini` gọi
   `search_knowledge("GRPO trong lab AI20K")`. Các từ "trong", "AI20K" không có trong KB nên được
   trọng số IDF cao nhất, kéo điểm xuống dưới 0.25. Cùng câu ở phiên #4 LLM gọi "GRPO" và trả lời
   đúng, tức là lỗi không ổn định. Đề xuất: sửa mô tả tham số `query` trong `tools.py` thành "chỉ
   gồm từ khoá trong câu hỏi, không thêm tên khoá học", hoặc cho retrieval bỏ qua từ không có trong
   KB khi đã có từ hiếm khớp heading.
3. **LLM yếu bỏ qua tool và bịa (baseline), nguyên nhân LLM.** `gpt-4.1-nano` không gọi tool ở 4/6
   câu và tự bịa câu trả lời nghe hợp lý. Đã sửa bằng `gpt-4.1-mini`. Còn sót: mini đôi khi thêm
   câu đệm không có trong tài liệu (câu 1, 2, 10). Đề xuất: thêm vào system prompt "không thêm lời
   khuyên ngoài tài liệu".

**Chi phí.** Tính từ usage Pipecat ghi trong log (token LLM, ký tự TTS, giây audio STT) theo bảng
giá OpenRouter, mọi phiên đo hôm nay (thử, 5 phiên tuning, 17 câu đánh giá, 30 câu hỏi tổng hợp
của người gọi) tốn khoảng **0,22 USD**; phiên thứ hai (10 câu) và lần chạy lại tình huống ngắt lời
thêm khoảng 0,06 USD. Riêng phiên đánh giá 17 câu khoảng 0,09 USD, tức khoảng
0,005 USD mỗi lượt, trong đó TTS chiếm khoảng 60%. Key OpenRouter dùng chung với một người khác,
nên số "đã dùng" trên OpenRouter cao hơn và không phản ánh riêng bài này. Credit chung cạn giữa phiên
đánh giá là lý do phiên dừng ở câu 17.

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
| Số liệu phiên tuning #4 (6 câu) | Cộng TTFB trung bình trong log: STT 2,07 + LLM 1,17 + TTS 1,50 = **4,74 s**. Thiếu thời gian chờ VAD 0,6 s và lần gọi LLM thứ hai sau tool, nên thấp hơn thực tế khoảng 1,7 s | Observer: **6,43 s** (p90 8,05). Đồng hồ client độc lập (`bot-started-speaking` trừ lúc phát xong câu hỏi): **6,16 s**. Hai cách đo chênh khoảng 0,27 s, nghĩa là cách đo mới đáng tin |
| Số liệu phiên đánh giá (17 câu) | — | Observer 6,33 s (p90 8,48), client 6,20 s |
