# Nhật ký R&D CineVandor

Mỗi lần chạy: ngày, đã tìm gì, đã thử gì, số liệu, đánh giá, nguồn. Đọc file này trước để không lặp lại.

## 2026-11-27 — Chatterbox: clone giọng từng nhân vật từ giọng gốc (tiếng Anh)

**Tìm hiểu**
- Chatterbox (Resemble AI) — MIT, pip `chatterbox-tts` 0.1.7 (26/03/2026). Có `exaggeration` (cảm xúc) + clone giọng từ file mẫu. Turbo (350M) chỉ tiếng Anh, có thẻ [laugh]/[chuckle], không có nút exaggeration. Bản đa ngôn ngữ 23 thứ tiếng: KHÔNG có tiếng Việt.
- Tiếng Việt clone giọng (chưa thử): VieNeu-TTS (pip `vieneu`), valtec-tts, ZeroTTS, KorvaTTS — cần kiểm tra giấy phép từng cái lần sau.
- Pipeline mã nguồn mở để tham khảo: pyvideotrans, VideoLingo, open-dubbing (Softcatala), OmniVoice-Studio.

**Đã thử** (nhánh `improve/2026-11-27-chatterbox-clone`, job `jobs/ep1-test`, EN = Chatterbox, VI = Edge như cũ)
- Engine mới tuỳ chọn `"engine": {"en":"chatterbox"|"chatterbox-turbo","vi":"edge"}`. Mẫu giọng mỗi nhân vật = cắt từ stem vocals của Demucs tại các câu gốc của nhân vật đó (≤12 s, bỏ khoảng lặng). Câu có "!" → exaggeration 0.75, còn lại 0.5 (ghi đè được bằng `"emotion"` trong từng câu).
- Lần chạy 1 (Chatterbox gốc, run 45874989065): OK. TTS 1477 s cho 36 câu/105 s video (~41 s/câu, ~14× thời lượng). Câu trễ: 4 câu, tổng 3.47 s (Edge cũ: 8 câu, 6.8 s). Kết quả: `out/ep1-test-chatterbox/`.
- Lần chạy 2 (run 45879635480): hỏng do lỗi gõ trong workflow của mình (dấu nháy), không phải do model.
- Lần chạy 3 (Chatterbox-Turbo, run 45879655972): OK. TTS 665 s (~18 s/câu, ~6× thời lượng). Câu trễ: 0. Kết quả: `out/ep1-test/`.
- Đo cao độ trung vị (Hz, thô — nền nhạc lẫn vào "gốc"): mc gốc 296 / Edge 198 / CB 286 / Turbo 333; buggy 432 / 142 / 224 / 139; jesse 485 / 333 / 372 / 372. Chỉ là chỉ báo, cần nghe tai.

**Đánh giá**
- Hướng clone-từ-giọng-gốc chạy được hoàn toàn miễn phí trên Actions CPU, mỗi nhân vật có giọng riêng tự động, không cần chọn giọng tay.
- Rủi ro: tốc độ. Bản gốc ~14× → tập 20 phút ≈ 4.7 giờ (vượt timeout 60 phút). Turbo ~6× → tập 20 phút ≈ 2 giờ: cần nâng timeout hoặc chia câu ra nhiều job song song (matrix).
- Nhân vật chỉ có 1 câu (kidA, jesse, shanks) có mẫu giọng rất ngắn → clone kém chắc chắn hơn.
- Chưa xác minh được bằng tai: cần người dùng nghe so sánh.

**Lần sau nên thử**: (1) matrix song song cho Turbo để chạy tập dài; (2) clone tiếng Việt bằng VieNeu-TTS/valtec-tts sau khi xác minh giấy phép; (3) WhisperX/pyannote để tự lấy mốc thời gian + người nói.

**Nguồn**: https://pypi.org/project/chatterbox-tts/ · https://huggingface.co/ResembleAI/chatterbox · https://resemble.ai/chatterbox-turbo · https://github.com/pnnbao97/VieNeu-TTS · https://github.com/tronghieuit/valtec-tts · https://huggingface.co/Pragmaticl/ZeroTTS · https://pypi.org/project/korvatts/ · https://github.com/Softcatala/open-dubbing · https://raw.githubusercontent.com/jianchang512/pyvideotrans/HEAD/README.md · https://raw.githubusercontent.com/Huanshere/VideoLingo/HEAD/README.md
