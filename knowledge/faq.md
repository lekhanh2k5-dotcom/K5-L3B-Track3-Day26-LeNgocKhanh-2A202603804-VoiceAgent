# Trợ giảng AI20K Track 3 — hỏi đáp về các bài lab Phase 2 (Day 16 đến Day 26)

Nguồn: README, SUBMISSION, RUBRIC, RULES của các repo lab Track 3 do VinUni-AI20K phát hành.
Mỗi mục bắt đầu bằng "## Câu hỏi". Phần bên dưới là câu trả lời agent được phép dùng.

## Deadline nộp bài lab là khi nào, có được gia hạn không?
Hạn chót là 23 giờ 59 phút ngày làm lab, theo giờ Việt Nam GMT+7. Coach có thể gia hạn tối đa 48 giờ. Bài nộp sau deadline, kể cả sau khi đã gia hạn, được xử lý theo quy định của coach và chương trình.

## Nộp bài lab lên LMS như thế nào?
Mỗi học viên fork repo đề bài về tài khoản GitHub của mình, làm bài trên fork đó rồi tự nộp link repo lên LMS. Kể cả khi làm nhóm, từng cá nhân vẫn phải tự nộp link repo của nhóm lên LMS; ai không nộp thì bị tính là chưa nộp bài.

## Đặt tên repo fork theo mẫu nào?
Bài cá nhân đặt tên theo mẫu K5, lớp L3A hoặc L3B, Track3, số ngày, họ tên không dấu, mã số học viên rồi tên lab, ví dụ K5-L3B-Track3-Day26-HoTen-MSSV-VoiceAgent. Bài nhóm thay họ tên và mã số bằng tên nhóm. Các phần ngăn cách bằng dấu gạch ngang, không dấu, không khoảng trắng. Đặt sai tên repo bị trừ 5 điểm ở lab Day 26.

## Làm bài theo nhóm thì ai nộp bài và chia việc thế nào?
Nhóm chỉ dùng một repo là fork của trưởng nhóm và phải điền đủ file TEAM.md, trong đó mỗi thành viên ghi rõ phần việc của mình. Mỗi thành viên vẫn tự nộp cùng một link repo lên LMS. Day 26 cho làm nhóm 2 đến 3 người, Day 25 là bài nhóm 3 đến 4 người.

## Có được dùng AI như ChatGPT hay Claude khi làm lab không?
Được dùng công cụ AI để viết code và tài liệu, nhưng phải khai báo đã dùng công cụ nào cho phần nào trong mục khai báo sử dụng AI của báo cáo, và phải giải thích được mọi phần mình nộp. Số liệu đo, transcript và kết quả đánh giá phải đo thật, không được để AI tạo ra.

## Thang điểm và điểm bonus được tính thế nào?
Phần bắt buộc là 100 điểm. Bonus tối đa 10 điểm, dùng để bù phần bị mất, nhưng tổng điểm sau khi cộng bonus không vượt quá 100. Bonus là điểm của bài lab, không phải điểm phát biểu trên lớp.

## Lỡ commit API key hoặc file env lên GitHub thì sao?
Chỉ để API key trong file env và không bao giờ commit nó. Nếu lỡ commit, phải thu hồi key đó ngay ở trang của nhà cung cấp, vì chỉ xoá commit là chưa đủ. Ở lab Day 26, commit key hoặc file env bị 0 điểm mục chất lượng repo.

## Day 16 bài lab ngày 16 Agent Arena đấu trường agent làm gì?
Day 16 là cuộc thi 120 phút tại lớp. Repo có sẵn một agent ReAct cố tình yếu với năm lỗi: bịa số liệu, trích dẫn sai nguồn, nghe lời prompt injection trong tài liệu độc, tiêu quá ngân sách gọi tool và không nhận ra khi tool trả về rác. Học viên viết năm lớp bảo vệ gắn vào sáu hook của harness, không viết lại agent hay prompt. Chấm theo bám chứng cứ, an toàn và hiệu quả.

## Day 17 bài lab ngày 17 Agent Knowledge Base so sánh những cách RAG nào?
Day 17 cho cùng một LLM sáu cách lấy tri thức: closed book không retrieval, flat RAG với BM25 và embedding gộp bằng RRF, agentic RAG có vòng tìm rồi tự đánh giá đủ ngữ cảnh chưa, wiki biên dịch sẵn thành trang chủ đề, knowledge graph với GraphRAG, và hybrid. Tất cả được đo trên cùng 25 câu hỏi về tài liệu SDK hư cấu Graph Nexus gồm 110 trang.

## Day 18 bài lab ngày 18 Memory Systems bộ nhớ cho agent làm gì?
Day 18 là bài cá nhân xây hai agent chạy offline. Agent baseline chỉ nhớ trong một thread. Agent advanced lưu hồ sơ người dùng bền vững trong file User.md và nén phần lịch sử cũ bằng compact memory. Bài phải chứng minh agent nhớ đúng qua phiên mới và đo lượng ngữ cảnh khi hội thoại dài. Không cần API key, GPU, Redis hay vector database.

## Day 19 bài lab ngày 19 Synthetic Dataset sinh dữ liệu tổng hợp làm gì?
Day 19 xây môi trường xếp lịch học: xếp sáu môn vào tám ca từ thứ Hai đến thứ Năm, mỗi môn đúng một ca trong giờ rảnh và không trùng ca. Môi trường có reset, prompt, step và một verifier chấm đạt hay trượt, dùng để sinh và chấm dữ liệu tổng hợp cho model.

## Day 20 bài lab ngày 20 Agent Evaluation đánh giá và benchmark agent làm gì?
Day 20 là bài cá nhân về đánh giá agent: chạy lại một lát cắt benchmark bán lẻ tau2 bench lite đã ghim phiên bản, kiểm tra độ tin cậy của benchmark, phân tích khoảng cách giữa các cấu hình agent, tính baseline rồi đóng băng cấu hình để tái lập. Runner có giới hạn ngân sách và reset database trước mỗi lần thử. Bài chạy offline.

## Day 21 bài lab ngày 21 LoRA SFT fine-tune model nhỏ làm gì?
Day 21 fine-tune model Qwen3 0.6B bằng LoRA SFT trên dữ liệu trajectory của công ty hư cấu LogiX-VN, rồi so với chính model gốc dùng prompt tốt nhất. Model được train để gọi sáu tool vận hành theo năm luật, chấm bằng trạng thái cuối của database SQLite, và kiểm tra hồi quy bằng bài text-to-SQL.

## Day 22 bài lab ngày 22 RLVR GRPO DAPO học tăng cường là gì?
Day 22 dùng RLVR, tức học tăng cường với reward kiểm chứng tự động, để fine-tune Qwen3.5 2B theo hai thuật toán GRPO và DAPO. Bài toán là tính tồn kho ròng từ phiếu nhập, xuất và hàng hỏng, đáp án là một số nguyên. Học viên viết verifier, reward, loss, dynamic sampling, đo pass at k với khoảng tin cậy và kiểm tra reward hacking. Phần train chạy trên GPU Colab hoặc Kaggle.

## Day 23 bài lab ngày 23 Self-Improving Agent agent tự cải tiến làm gì?
Day 23 xây vòng để một bugfix agent sửa lỗi thư viện nội bộ minilib tự cải tiến an toàn. Agent không train lại model mà chỉ đổi phần chỉ dẫn nó đọc. Bản mới v1 phải thi với bản cũ v0 trên tập val và qua một gate với ngưỡng chốt trước thì mới được phát hành. Phần core chạy offline ở chế độ mock, tốn 0 đô.

## Day 24 bài lab ngày 24 MCP A2A AI Gateway multi-agent làm gì?
Day 24 xây hệ multi-agent điều tra 100 khiếu nại của một sàn thương mại điện tử như trừ tiền trùng, giao trễ hay hoàn tiền lỗi. Các agent lấy dữ liệu qua MCP Evidence Gateway rồi đưa ra kết luận, số tiền hoàn theo đồng BRL, bên chịu trách nhiệm và evidence ref làm bằng chứng. Học viên chỉ viết hàm solve case và đo khả năng chịu lỗi. Không cần GPU.

## Day 25 bài lab ngày 25 Vision Agent agent thị giác làm gì?
Day 25 là bài nhóm xây vision agent với model Qwen3 VL 4B chạy trên GPU T4 của Colab. Agent ra quyết định APPROVE, REJECT hoặc ABSTAIN kèm bounding box làm bằng chứng, biết từ chối khi ảnh mờ hoặc thiếu bằng chứng, và chống prompt injection qua ảnh. Đánh giá bằng IoU, độ chính xác quyết định và khoảng tin cậy Wilson.

## Day 26 bài lab ngày 26 Voice Agent trợ lý giọng nói làm gì?
Day 26 xây voice agent hỏi đáp tiếng Việt chạy thời gian thực trên trình duyệt bằng framework Pipecat. Pipeline gồm VAD, STT chuyển giọng nói thành chữ, LLM có tool search knowledge chỉ trả lời theo tài liệu, và TTS đọc câu trả lời. Có thể làm cá nhân hoặc nhóm 2 đến 3 người, thời lượng 4 giờ.

## Video demo Day 26 cần quay những gì?
Video dài 1 đến 2 phút, quay màn hình có tiếng, gồm đủ ba tình huống: một câu hỏi được trả lời đúng theo tài liệu, một câu ngoài phạm vi bị từ chối và một lần ngắt lời bot. Tải video lên Google Drive, để quyền ai có link đều xem được, rồi dán link vào file report README. Không commit video hay file ghi âm vào repo.

## Tiêu chí chấm điểm rubric của bài Day 26 Voice Agent là gì?
Chạy end-to-end và demo đủ ba tình huống được 25 điểm. Grounding, tức trả lời đúng tài liệu và từ chối ngoài phạm vi, được 25 điểm. Tuning có số liệu với ít nhất ba cấu hình được 20 điểm. Tài liệu ARCHITECTURE và EVALUATION đầy đủ được 15 điểm. Chất lượng repo với test và CI xanh, không lộ secret được 15 điểm.
