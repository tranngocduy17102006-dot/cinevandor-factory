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

## 2026-11-28 — VieNeu-TTS v3 Turbo cho tiếng Việt (THÀNH CÔNG) + thử xoá dải chữ (hỏng)

**Phát hiện**
1. VieNeu-TTS v3 Turbo — https://github.com/pnnbao97/VieNeu-TTS · pip `vieneu` 3.8.5 (19/11/2026), commit mới nhất 26/11/2026. Mã: Apache-2.0 (file LICENSE); README ghi "License: Apache 2.0 (Free to use)". Trang HF model card (pnnbao-ump/VieNeu-TTS-v3-Turbo) chưa đọc được trực tiếp → nên xác nhận thêm. Lưu ý: v4 là bản đóng (chỉ qua API trả phí), v3 Turbo là bản mở mới nhất. Chạy ONNX trên CPU không cần torch, clone giọng từ 3–8 s, 25 giọng có sẵn (17 giọng Bắc: Adam bựa, Trúc Ly, Thiện Minh, Mai Anh, Hải Đăng, Thiền Tâm Đức, Ngọc Huyền, Minh Đức, Phạm Tuyên, Xuân Vĩnh, Thanh Bình, Ngọc Linh, Đoan Trang, Quỳnh Anh, Quốc Tuấn...). Thẻ cảm xúc thử nghiệm [cười] [thở dài] [hắng giọng]. Đánh giá: GIÁ TRỊ CAO cho kênh Mr.sacred beast.
2. video-subtitle-remover (YaoFANGUK) — https://github.com/YaoFANGUK/video-subtitle-remover · Apache-2.0, commit cuối 30/06/2026, trọng số nằm sẵn trong repo (602 MB: STTN, LAMA, ProPainter). CLI: `backend/main.py -i -o -c YMIN YMAX XMIN XMAX --inpaint-mode sttn-auto|lama|...`. Phát hiện quan trọng: video gốc của đối tác ĐÃ bị làm mờ sẵn 2 dải (trên y≈0–52, dưới y≈438–570, x≈36–990) → không còn chữ để "xoá", chỉ có thể vẽ lại (inpaint) cả dải cao ~130 px → chất lượng không chắc. Giá trị: trung bình.
3. OpenShorts — https://github.com/mutonby/openshorts · MIT, commit 26/11/2026. Tự cắt video dài thành Shorts 9:16 (chọn đoạn hay bằng Gemini — key miễn phí — hoặc LLM local; reframe theo khuôn mặt; phụ đề). CPU 5–8 phút cho video 8 phút → chạy được trên Actions. Chưa thử. Giá trị: trung bình-cao cho quảng bá.
4. Đã xem, bỏ qua: các công cụ chấm CTR thumbnail trên Product Hunt (đóng/trả phí); YouTube MCP server mã nguồn mở (người dùng đã có connector vidIQ + Windsor.ai làm được phần lớn việc này).

**Thử nghiệm 1 — VieNeu (nhánh `improve/2026-11-28-vieneu`, job `jobs/ep1-test`, EN = Edge như cũ, VI = VieNeu)**
- Engine tuỳ chọn mới: `"engines": {"vi": "vieneu"}` + `"vieneu_voices": {"vi": {nhân vật: "<tên giọng có sẵn>" | "clone"}}`. "clone" = clone giọng gốc của nhân vật cắt từ stem vocals Demucs (dùng lại build_refs).
- Cấu hình thử: mc + buggy = clone giọng gốc; shanks = Thiện Minh; kidA = Trúc Ly; jesse = Ngọc Huyền; kidB = Hải Đăng.
- Run 46049421316: hỏng do mình đặt sai tên giọng ("Ly" không tồn tại) — tên thật lấy từ log.
- Run 46050681431: OK. Tốc độ TTS ≈ 1.0 s cho mỗi câu ~1.5 s audio (nhanh hơn thời gian thực; Chatterbox gốc ~41 s/câu). Lần nạp đầu ~20 s. Cả bước VI (TTS + trộn + xuất 3 video) 224 s.
- Câu trễ VI: 1 câu / 0.8 s (Edge cũ trên EP1: 9 câu / 9.02 s). Không câu nào bị bỏ.
- Kết quả: `out/ep1-test/ep1-test_vi_sub.mp4` (+ _final, _audio.mp3). Chưa nghe bằng tai — cần người dùng nghe.
- Ghi chú: file *_final.mp4 ~52 MB vượt mức khuyến nghị 50 MB của GitHub (chỉ cảnh báo).

**Thử nghiệm 2 — VSR (nhánh `improve/2026-11-28-vsr`, workflow riêng `vsr.yml`, chỉ đọc bản sao jobs/ep1/video.mp4, ghi ra out/vsr-test)**
- Run 46049636853: hỏng sau ~2.5 phút ở bước chạy docker `eritpchy/video-subtitle-remover:1.4.0-cpu`; không đọc được log từ môi trường này (log tải qua tên miền bị chặn). Nghi do kéo image/cấu hình docker. Lần sau: cài từ mã nguồn (pip paddlepaddle CPU + torch CPU + requirements) thay vì docker, và in lỗi ra report.
- dub.yml trên nhánh này có `branches-ignore` để không chạy lại dub.

**Lần sau nên thử**: (1) VieNeu clone cho TẤT CẢ nhân vật vs giọng có sẵn — người dùng nghe chọn; thêm thẻ [cười]/[thở dài] cho câu cảm xúc; (2) VSR cài từ mã nguồn, chỉ thử 20 s, so sánh LAMA vs STTN; (3) OpenShorts cắt Shorts từ tập đã lồng tiếng; (4) WhisperX/pyannote cho video không phụ đề.

**Nguồn**: https://github.com/pnnbao97/VieNeu-TTS · https://pypi.org/project/vieneu/ · https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo · https://github.com/YaoFANGUK/video-subtitle-remover · https://hub.docker.com/r/eritpchy/video-subtitle-remover · https://github.com/mutonby/openshorts

## 2026-11-29 — Tự "nghe" tiếng Trung: faster-whisper + nhận diện người nói sherpa-onnx (thử trên bản sao EP1)

**Phát hiện**
1. faster-whisper (SYSTRAN) — https://github.com/SYSTRAN/faster-whisper · MIT; trọng số Whisper MIT. Chạy CPU int8. ĐÃ THỬ (xem dưới). Giá trị: CAO cho video không có phụ đề (tự ra lời thoại gốc + mốc thời gian).
2. sherpa-onnx (k2-fsa) — https://github.com/k2-fsa/sherpa-onnx · Apache-2.0, bản 2.0.3 (~23/11/2026, có sửa phân cụm người nói #4240). Model: pyannote segmentation-3.0 (MIT) + 3D-Speaker eres2net zh-cn (Apache-2.0), tải từ GitHub releases, KHÔNG cần token HF. ĐÃ THỬ. Giá trị: thấp-trung bình (chỉ làm gợi ý).
3. Fun-ASR-Nano-2512 (Tongyi/Alibaba) — https://huggingface.co/FunAudioLLM/Fun-ASR-Nano-2512 · model card ghi Apache-2.0; toolkit funasr 1.4.29 (PyPI, ~23/11/2026, MIT). Chuyên tiếng Trung + Nhật + phương ngữ; chạy CPU qua llama.cpp/GGUF; mốc thời gian chỉ có ở bản checkpoint ModelScope; không tự nhận người nói. SenseVoiceSmall: chưa đọc được giấy phép (trang HF bị chặn) → chưa dùng. Giá trị: trung bình, ứng viên nếu Whisper nghe sai tên riêng. Chưa thử.
4. IndexTTS-2.5 (Bilibili, 10/08/2026) — https://github.com/index-tts/index-tts · "bilibili Model Use License Agreement": cho dùng thương mại (trừ công ty >100 triệu MAU hoặc >1 tỷ NDT doanh thu), phải giữ thông báo bản quyền. Cảm xúc điều khiển bằng vector 8 chiều, có chỉnh tốc độ. Ngôn ngữ: zh/en/ja/es/ar — KHÔNG có tiếng Việt. Cần GPU NVIDIA ~6 GB → không chạy được trên Actions CPU; chỉ có thể Colab T4. Giá trị: thấp lúc này (Chatterbox-Turbo đã đủ cho EN).
5. Video2X 6.4.0 — https://github.com/k4yt3x/video2x · AGPL-3.0 (dùng công cụ cho video của mình thì OK). Real-ESRGAN/Real-CUGAN/Anime4K/RIFE nhưng cần GPU Vulkan → không chạy trên Actions CPU; có sổ Colab (T4 miễn phí). REAL-Video-Enhancer 2.4.1 (AGPL-3.0) cũng cần GPU. Giá trị: trung bình cho việc nâng 1026x576, chỉ qua Colab. Chưa thử.
- Đã xem, bỏ qua: các tiện ích tạo chapter/thumbnail (đóng hoặc trả phí; connector vidIQ đã có generate_video_chapters / score_thumbnail); MiniMax-Remover (xoá vật thể video, cần GPU).

**Thử nghiệm** (nhánh `improve/2026-11-29-asr`, workflow riêng `asr.yml`, chỉ đọc bản sao jobs/ep1 trong /tmp, ghi ra out/asr-test*, dub.yml có `branches-ignore` cho nhánh này; script `scripts/asr.py` độc lập, dub.py không đổi)
- Quy trình: Demucs tách giọng (87 s) → faster-whisper trên stem giọng 16 kHz (ép tiếng Trung, VAD) → sherpa-onnx phân người nói với 6 cấu hình → so với 36 câu làm tay trong jobs/ep1/job.json.
- Run 46175858210 (OK, tổng ~5 phút gồm cài đặt): 
  - large-v3-turbo: 50 s cho 105 s audio; 36 đoạn; khớp 31/36 câu làm tay; lệch đầu câu trung vị +0.26 s, trung bình tuyệt đối 0.52 s. Lời Trung chính xác (sai nhẹ tên riêng: 大蜜堡/大米宝 = One Piece).
  - small: 26 s; khớp 31/36; lệch trung vị +0.16 s, TB 0.54 s; chất lượng chữ kém hơn một chút.
  - Phát hiện: đoạn 7–20 s (bọn trẻ trêu Jesse) là TIẾNG NHẬT, Whisper vẫn chép đúng ý bằng tiếng Nhật. Đoạn 87–101 s (Buggy la hét, cười) không bắt được.
  - Người nói: nhanh (14 s) nhưng yếu: độ thuần 0.83 (mốc "tất cả là mc" đã là 0.72); mc bị tách 3 cụm, các nhân vật phụ (jesse/kidB/buggy) bị gộp chung. → chỉ dùng làm gợi ý, phân vai vẫn cần người/Claude.
  - Mốc trong job.json làm tay là số tròn (0, 3, 6...) → mốc ASR (có cả giờ kết thúc = `zh_end`, dub.py đã hỗ trợ) chính xác hơn ~0.5 s.
- Run 2 (tự nhận ngôn ngữ + VAD mềm 0.3): TỆ HƠN — khớp 25/36, bỏ mất đoạn tiếng Nhật. Giữ cấu hình ép "zh".
- File: out/asr-test/{report.json, transcript_*.json, draft_job_lines.json, matched_vs_handmade.json}.

**Đánh giá**: Nên đưa vào nhà máy dạng bước tuỳ chọn "nháp lời thoại": video mới không phụ đề → Actions tự ra draft_job_lines.json (lời gốc + start/zh_end) trong ~3 phút → Claude dịch EN/VI + gán vai → job.json. Tiết kiệm khâu gõ mốc tay và giảm câu trễ. Không dùng diarization để tự gán vai.

**Lần sau nên thử**: (1) điền `zh_end` từ ASR vào bản sao job EP1 rồi chạy dub để đo số câu trễ; (2) Fun-ASR-Nano GGUF so với Whisper về tên riêng; (3) Video2X qua Colab cho 1 đoạn 20 s; (4) OpenShorts (từ 28/11) vẫn chưa thử.

**Nguồn**: https://github.com/SYSTRAN/faster-whisper · https://github.com/k2-fsa/sherpa-onnx · https://pub.dev/packages/sherpa_onnx/changelog · https://huggingface.co/FunAudioLLM/Fun-ASR-Nano-2512 · https://raw.githubusercontent.com/QwenAudio/Fun-ASR/main/README.md · https://pypi.org/project/funasr/ · https://huggingface.co/IndexTeam/IndexTTS-2.5 · https://github.com/index-tts/index-tts · https://scancode-licensedb.aboutcode.org/bilibili-model-ula-2025-09-09.html · https://github.com/k4yt3x/video2x · https://github.com/TNTwise/REAL-Video-Enhancer

## 2026-11-30 — MOSS-TTS-Nano (ONNX CPU) làm engine EN thay Chatterbox-Turbo (chưa đạt)

**Phát hiện**
1. MOSS-TTS-Nano (OpenMOSS) — https://github.com/OpenMOSS/MOSS-TTS-Nano · mã Apache-2.0 (file LICENSE), model card HF `apache-2.0`. 100M tham số, bản ONNX chạy CPU không cần torch lúc suy luận, clone giọng từ file mẫu, 48 kHz stereo. 20 ngôn ngữ (có EN, zh, ja) — KHÔNG có tiếng Việt. Commit mới nhất 28/11/2026. ĐÃ THỬ (xem dưới). Giá trị: trung bình-thấp lúc này.
2. AutoClip (zhouxiaoka) — https://github.com/zhouxiaoka/autoclip · MIT, commit 30/11/2026. "OpusClip mã nguồn mở": cắt video dài thành Shorts, phụ đề, ảnh bìa, tiêu đề, có MCP server. Ứng dụng desktop (cần máy tính) → chỉ chạy được trên Actions nếu tách phần CLI. Đối thủ của OpenShorts (28/11, vẫn chưa thử). Chưa thử.
3. TheAnimeScripter 2.x — https://github.com/NevermindNilas/TheAnimeScripter · AGPL-3.0, commit 29/11/2026. Nâng độ phân giải anime bằng model nhẹ (SPAN, ShuffleCUGAN...) + khôi phục (DeJPEG/DeH264); trên Linux có đường OpenVINO chạy CPU → có thể thử trên Actions cho 1 đoạn 20 s (chậm). Chưa thử. Giá trị: trung bình cho video 1026x576.
4. videowipe (KKenny0) — https://github.com/KKenny0/videowipe · GPL-3.0, commit 29/11/2026, có Docker CPU, STTN/ProPainter. Cùng hạn chế như VSR: video gốc đã bị làm mờ sẵn, chỉ có thể vẽ lại cả dải. Chưa thử.
5. Bỏ qua: v-tts (tronghieuit, tiếng Việt clone giọng CPU) — giấy phép CC BY-NC 4.0 = KHÔNG dùng thương mại. Các YouTube MCP server mã nguồn mở — đã có connector vidIQ/Windsor.ai.

**Thử nghiệm** (nhánh `improve/2026-11-30-moss-nano`, job `jobs/ep1-test` = bản sao EP1, chỉ EN, `"engines":{"en":"moss"}`, `"langs":["en"]`; engine mới tuỳ chọn trong dub.py, mẫu giọng = build_refs như Chatterbox; MOSS ghim commit dc75ef9)
- Run 46294795488: hỏng — runner nhận "shutdown signal" ~4 phút sau khi bắt đầu Dub (không có log vì tail đệm). RAM ở các run sau chỉ ~5.4/7.9 GB → nguyên nhân chưa rõ (có thể do thread_count=cpu_count). Đã đổi sang 4 luồng + ghi log trực tiếp.
- Run 46295562592: OK. Smoke 1 câu: 41 s (gồm tải model). TTS 36 câu: 413 s (~11.5 s/câu, ~3.9× thời lượng; Chatterbox-Turbo 665 s). NHƯNG model hay "nói lan man" không dừng (vd "Find Roger." ra 7.7 s) → 27/36 câu trễ, dồn tới 9 s. Không dùng được.
- Run 3 (sửa: giới hạn số frame theo số từ, 12.5 frame/s × (0.45 s/từ + 1 s), cắt khoảng lặng đầu/cuối): OK. TTS 352 s (~3.3×). Câu trễ >0.3 s: 8 câu, tổng ~8.6 s (Edge cũ 8 câu/6.8 s; Chatterbox-Turbo 0). 17/36 câu chạm trần → có thể bị cắt cụt cuối câu. Kết quả: `out/ep1-test/` trên nhánh.
- RAM đỉnh ~5.4 GB / 7.9 GB.

**Đánh giá**: Nhanh hơn Chatterbox-Turbo ~2× nhưng không tự dừng đúng lúc → câu bị cụt/lan man, trễ nhiều hơn. Chưa nên đưa vào nhà máy; EN vẫn nên dùng Chatterbox-Turbo (hoặc Edge). Có thể xem lại khi MOSS ra bản mới hoặc nếu người dùng nghe thấy giọng hay hơn hẳn.

**Lần sau nên thử**: (1) điền `zh_end` từ ASR (29/11) vào bản sao EP1 rồi đo câu trễ với lip_timing của main; (2) OpenShorts/AutoClip cắt Shorts từ tập đã lồng tiếng; (3) TheAnimeScripter OpenVINO CPU nâng 1 đoạn 20 s; (4) Chatterbox-Turbo chạy song song (matrix) cho tập dài.

**Nguồn**: https://github.com/OpenMOSS/MOSS-TTS-Nano · https://huggingface.co/OpenMOSS-Team/MOSS-TTS-Nano-100M · https://github.com/zhouxiaoka/autoclip · https://github.com/NevermindNilas/TheAnimeScripter · https://github.com/KKenny0/videowipe · https://github.com/tronghieuit/v-tts

## 2026-12-01 — ZONOS3-Mini (Zyphra): 1 model clone giọng cả EN + VI, chạy CPU — dựng được server trên Actions, CHƯA ra tiếng

**Phát hiện**
1. ZONOS3-Mini (Zyphra, blog HF 12/11/2026) — https://huggingface.co/Zyphra/ZONOS3-Mini · https://github.com/Zyphra/ZONOS3-Mini · mã MIT, trọng số Apache-2.0 (dùng thương mại OK). 800M tổng/~100M hoạt động (MoE), 43 ngôn ngữ CÓ tiếng Việt + Anh, clone giọng từ mẫu (tới 60 s), 44.1 kHz, có điều khiển cảm xúc/giọng qua steer.gguf (tuỳ chọn). Có server C++/ggml chạy CPU không cần Python. ~239k lượt tải/tháng. ĐÃ THỬ (dưới). Giá trị: CAO nếu chạy được — một model thay cả Edge+VC cho EN lẫn VI, mỗi nhân vật giọng riêng.
2. VoxCPM2 (OpenBMB) — https://github.com/OpenBMB/VoxCPM · Apache-2.0, 2B, 30 ngôn ngữ có tiếng Việt, clone + thiết kế giọng; có `--device cpu` nhưng không công bố tốc độ CPU (2B → chắc chậm). Chưa thử. Ứng viên dự phòng cho ZONOS3.
3. OmniVoice Vietnamese (termanteus) — https://huggingface.co/termanteus/omnivoice-vietnamese · dữ liệu huấn luyện CC-BY-NC-SA-4.0 (research only), không ghi giấy phép trọng số → coi như KHÔNG dùng thương mại; cần CUDA. Bỏ qua.
4. opensource-clipping (NaufalRizqullah) — https://github.com/NaufalRizqullah/opensource-clipping · MIT, ~400 sao. Cắt Shorts tự động, Whisper có chế độ CPU, mặc định cần key Gemini (miễn phí có giới hạn). Thêm 1 ứng viên cạnh OpenShorts/AutoClip; chưa thử.
5. Đã xem, bỏ qua: VoiceStudio (debpalash, AGPL-3.0; số sao 117k trông bất thường → độ tin cậy chưa rõ, là app desktop); QualityScaler 2026.2 (app Windows, CPU rất chậm, chưa rõ giấy phép); các YouTube Studio MCP mã nguồn mở (đã có vidIQ/Windsor.ai).
- Ghi chú: main giờ dùng `edge+vcline` (Edge → Chatterbox VC theo từng câu) + `lip_timing` + chạy matrix song song.

**Thử nghiệm** (nhánh `improve/2026-12-01-zonos3`, job `jobs/ep1-test` = bản sao EP1, `"engines":{"en":"zonos","vi":"zonos"}`, `lip_timing: true`. dub.yml trên nhánh: chỉ chạy khi push nhánh này, lưu kết quả về CHÍNH nhánh này — không đụng main. Log: out/ep1-test/smoke.txt, dub_log.txt)
- Run 46484715627: hỏng — đoạn code mẫu trên model card HF (`pip install git+https://github.com/Zyphra/Zonos.git`, `from zonos.model import Zonos`) là thư viện Zonos cũ, không chạy với ZONOS3 (`No module named zonos.backbone`).
- Run 46486569930: hỏng — `hf download --include 'gguf/*'` tải cả thư mục 9.3 GB → lỗi ghi (đĩa runner chỉ còn ~7 GB sau khi cài torch).
- Run 46488029336: server dựng THÀNH CÔNG trên runner CPU: chỉ tải 3 file (backbone-ptq.gguf 0.66 GB + zac-keep2.gguf 0.45 GB + spk-encoder.gguf 45 MB), `cmake -B build && cmake --build build -j4` OK (cần Rust — runner có sẵn), khởi động bằng `scripts/start-zonos3.sh -y --no-browser`, sẵn sàng sau ~30 s, warmup 8.9 s. Bộ giải mã warmup RTF ~3 (4.7 s cho 1.5 s âm thanh) → có thể chậm. NHƯNG mọi yêu cầu bị 400: "reference-mode cloning of audio requires zac-encoder.gguf and ssl-teacher.gguf" — mặc định server clone kiểu "raw reference".
- Đã sửa (chưa chạy vì hết 3 lượt/ngày): thêm `"speaker_mode": "embedding"` vào yêu cầu /v2/generate (dùng spk-encoder.gguf đã có). Ngôn ngữ: EN = `en_us`; VI thử `vi` rồi `vi_vn`/`vie` (mã đúng nằm trong model/src/zonos3/registries/languages.json, chưa đọc được).
- Chưa có số liệu tốc độ/câu trễ/chất lượng.

**Lần sau nên thử**: (1) chạy lại nhánh zonos3 (đã có sửa speaker_mode) — đo s/câu, câu trễ, nghe thử EN+VI; nếu chậm, tăng threads hoặc chỉ dùng cho VI; (2) nếu cảm xúc cần, tải thêm steer.gguf (nhỏ?) và thử `controls`; (3) VoxCPM2 làm phương án B; (4) các mục cũ: zh_end từ ASR, Shorts (OpenShorts/AutoClip/opensource-clipping), TheAnimeScripter CPU.

**Nguồn**: https://huggingface.co/blog/Zyphra/zonos3-mini · https://huggingface.co/Zyphra/ZONOS3-Mini · https://github.com/Zyphra/ZONOS3-Mini · https://github.com/OpenBMB/VoxCPM · https://huggingface.co/termanteus/omnivoice-vietnamese · https://github.com/NaufalRizqullah/opensource-clipping · https://github.com/debpalash/voicestudio · https://github.com/Djdefrag/QualityScaler/releases/tag/2026.2

## 2026-12-02 — ZONOS3 tiếng Việt (chạy được nhưng KHÔNG dùng được) + Anime4KCPP nâng nét trên CPU (chạy được, lợi ích nhỏ)

**Phát hiện**
1. Anime4KCPP v3 (TianZerL) — https://github.com/TianZerL/Anime4KCPP · lõi MIT, module video GPL-3.0 (dùng cho video của mình OK), ~2k sao, commit cuối 05/07/2026. CLI `ac_cli` chạy CPU (AVX512 trên runner), model ACNet/ARNet. ĐÃ THỬ (dưới). Lưu ý build: thư viện stb đã chuyển `stb_image_resize2.h` vào `deprecated/` (19/11/2026) → phải clone stb rồi chép file ra và truyền `-DAC_PATH_STB`.
2. OmniVoice (k2-fsa) — https://github.com/k2-fsa/OmniVoice · 17.6k sao, mã Apache-2.0, pip `omnivoice` 0.2.1 (16/07/2026), 600+ ngôn ngữ, clone giọng, thẻ [laughter]/[sigh]. NHƯNG model card chính thức ghi trọng số "CC-BY-NC" → KHÔNG dùng thương mại. (Bản GGUF CC-TM/Serveurperso tự ghi apache-2.0 — không tin, vì bản gốc là NC.) Bỏ qua.
3. Kokoro-Vietnamese (anphunl / contextboxai) — https://huggingface.co/anphunl/Kokoro-Vietnamese · card ghi apache-2.0 nhưng dữ liệu (LarVoice) không rõ giấy phép; 14 giọng cố định, không clone, không ghi giọng Bắc/Nam. Giá trị thấp (VieNeu đã hơn). Chưa thử.
4. Shorts tự động: thêm ứng viên OpenClipper (GrepCut), podcli, vidpipe, clipping-cli — chưa xác minh giấy phép/độ tin cậy; OpenShorts (28/11) vẫn là ứng viên chính, chưa thử (cần key Gemini).
5. YouTube MCP mã nguồn mở (youtube-mcp, youtube-uploader-mcp, YouTube Studio MCP…): bỏ qua — đã có connector vidIQ/Windsor.ai.

**Thử nghiệm 1 — ZONOS3-Mini tiếng Việt** (nhánh `improve/2026-12-02-zonos3-vi`, từ nhánh zonos3 hôm qua; job `jobs/ep1-test`, `"langs":["vi"]`, `"engines":{"vi":"zonos"}`, 4 yêu cầu song song, lỗi âm thanh → thử lại → Edge dự phòng)
- Ghi chú: run sau sửa `speaker_mode` hôm qua ĐÃ chạy (EN): ~20 s/câu, chết ở câu 34 do file âm thanh hỏng (duration N/A) → hôm nay thêm kiểm tra + thử lại.
- Run 46713659033: OK. Mã tiếng Việt đúng là `vi` (vi_vn/vie → 400). Smoke 1 câu: 13.5 s cho 2.27 s âm thanh.
- 36 câu VI: 556 s (4 luồng song song; mỗi yêu cầu chậm lại còn ~60 s → song song gần như không lợi). Không câu nào lỗi/bỏ.
- VẤN ĐỀ LỚN: model "nói lan man" như MOSS — câu 19 ra 24 s, câu 34 ra 25.7 s, nhiều câu 8–10 s → 35/36 câu trễ, dồn tới 38 s. Không dùng được nếu không giới hạn độ dài (server không có tham số max frames rõ ràng).
- Mọi nhân vật dùng mẫu giọng cả nhân vật (mẫu câu < 3 s).
- File: out/ep1-test/ep1-test_vi_final.mp4 trên nhánh (54 MB, timing hỏng — chỉ để nghe chất giọng).

**Thử nghiệm 2 — Anime4KCPP** (nhánh `improve/2026-12-02-anime4k`, workflow riêng `upscale.yml`, dub.yml có `branches-ignore` cho nhánh này; chỉ đọc bản sao jobs/ep1/video.mp4, 10 s từ giây 30)
- Run 46714950052: hỏng build (thiếu stb_image_resize2.h — xem trên).
- Run 46717717277: OK. Build ~3 phút. Ảnh 1026x576→2052x1152: acnet-f8b8-hdn 0.17 s, arnet-f8b16-hdn 0.43 s, acnet-f8b18-hdn 0.28 s. Video 10 s (300 khung, 30 fps): 47.9 s (~6.3 khung/s, ~4.8× thời lượng) → tập 20 phút ≈ 1.6 giờ CPU, RAM ~0.75 GB.
- Chất lượng: độ nét cạnh (phương sai bộ lọc cạnh) tăng chỉ ~3–4% so với phóng lanczos thường (72.9 → 75.5–76.0). Nhìn: chữ/viền hơi gọn hơn, không khác biệt lớn — video gốc là phong cách AI bán-thực, không phải anime nét phẳng nên ACNet ít tác dụng.
- File: out/upscale-test/{compare_left-lanczos_right-a4k.mp4, frame_left-lanczos_right-*.png, clip_a4k_1080p.mp4, log.txt}.

**Đánh giá**
- ZONOS3: dừng hướng này. Chậm (~15 s/câu hiệu dụng) + độ dài câu không kiểm soát. VI tiếp tục dùng VieNeu (28/11: ~1 s/câu, 1 câu trễ).
- Anime4KCPP: miễn phí, chạy được trên Actions, nhưng lợi ích nhỏ → chỉ nên thêm dạng tuỳ chọn nếu người dùng thấy khác biệt khi xem; nâng cấp thật sự cần Real-ESRGAN/Video2X qua Colab GPU.

**Lần sau nên thử**: (1) đưa VieNeu (nhánh 28/11) lên bản main hiện tại (edge+vcline, lip_timing, matrix) — đây là cải tiến VI đáng nhất; (2) Real-ESRGAN animevideov3 qua ncnn-vulkan trên CPU (lavapipe) hoặc Colab cho 10 s để so với Anime4K; (3) zh_end từ ASR; (4) Shorts (OpenShorts).

**Nguồn**: https://github.com/TianZerL/Anime4KCPP · https://github.com/nothings/stb · https://github.com/k2-fsa/OmniVoice · https://huggingface.co/k2-fsa/OmniVoice · https://pypi.org/project/omnivoice/ · https://huggingface.co/CC-TM/OmniVoice-GGUF · https://huggingface.co/anphunl/Kokoro-Vietnamese · https://github.com/GrepCut/OpenClipper · https://github.com/mutonby/openshorts · https://github.com/Zyphra/ZONOS3-Mini

## 2026-12-03 — Đưa VieNeu lên nhà máy hiện tại (edge+vcline, lip_timing, matrix): 0 câu trễ, nhanh gấp ~1.2–2.4 lần

**Phát hiện**
1. Chatterbox (Resemble AI) — từ 08/2026 Resemble ngừng hỗ trợ thương mại, giữ mã/trọng số MIT dạng "lưu trữ nghiên cứu", không cập nhật nữa. Multilingual V3 (10/06/2026) có thêm tiếng Việt nhưng chính Resemble ghi CER tiếng Việt 75% — không đạt, khuyên không dùng thương mại. → Giấy phép MIT vẫn cho dùng Chatterbox-VC (nhà máy đang dùng), nhưng nên ghim phiên bản (chatterbox-tts chưa ghim trong dub.yml) vì sẽ không có bản sửa lỗi. Nguồn: https://www.resemble.ai/resources/chatterbox-multilingual-v3-tts-with-embedded-watermarking-for-25-languages · https://www.resemble.ai/learn/models/chatterbox-multilingual
2. Qwen3-ASR (Alibaba Qwen) — https://github.com/QwenLM/Qwen3-ASR · pip `qwen-asr`, 0.6B/1.7B, 52 ngôn ngữ (có zh + 22 phương ngữ, ja, vi), Qwen3-ForcedAligner-0.6B cho mốc thời gian từng chữ (zh/ja). Hỗ trợ Transformers từ 26/06/2026. README không ghi giấy phép (chưa xác minh — kiểm tra HF model card trước khi dùng). Ví dụ chỉ GPU; 0.6B có thể chạy CPU chậm. Ứng viên thay faster-whisper nếu cần tên riêng/phương ngữ chuẩn hơn. Chưa thử.
3. FunClip (ModelScope) — https://github.com/modelscope/FunClip · MIT, ~6.4k sao. Cắt clip/Shorts dựa trên nhận dạng tiếng Trung (FunASR) + LLM chọn đoạn, chạy CPU. Hợp với video nguồn tiếng Trung. Chưa thử.
4. OpenShorts — https://github.com/mutonby/openshorts · MIT (thư mục cloud/ giấy phép riêng), ~9.7k sao, ảnh Docker mặc định CPU, có CLI `pip install openshorts` + MCP stdio. Cần key Gemini (miễn phí có giới hạn) cho chọn đoạn; có thể thay bằng LLM local. Bám khuôn mặt người → chưa chắc ổn với nhân vật hoạt hình. Chưa thử.
5. SEDiT (arXiv 2605.14894) — xoá phụ đề không cần mặt nạ bằng diffusion 1 bước, nhưng cần GPU cỡ A800, chưa thấy mã/trọng số → bỏ qua.
- Đã xem, bỏ qua: YouTube MCP mã nguồn mở (đã có vidIQ/Windsor.ai); bảng "awesome-ai-video-for-creators" (0 sao, chỉ dùng để dò).

**Thử nghiệm** (nhánh `improve/2026-12-03-vieneu-main` từ main hiện tại; engine tuỳ chọn mới `"vieneu"` và `"vieneu+vcline"` trong dub.py + `"langs"` để chạy riêng 1 ngôn ngữ; `vieneu==3.8.5`; dub.yml trên nhánh chỉ chạy jobs/ep1-test*, lưu kết quả về chính nhánh; 3 bản sao EP1, cùng `lip_timing:true, auto_gender:false, lead_in:0.15` như ds1p4; chỉ VI)
- Run 46939277167 (OK, 3 job song song):
  - A `ep1-test` = edge+vcline (cấu hình nhà máy hiện tại): 542 s, câu trễ >0.3 s: 4 câu / 1.98 s.
  - B `ep1-test-c` = vieneu+vcline (giọng có sẵn Hải Đăng/Thiện Minh/Trúc Ly/Ngọc Huyền → đổi sang giọng gốc từng câu): 458 s, 0 câu trễ.
  - C `ep1-test-b` = vieneu clone thẳng giọng gốc (mẫu theo nhân vật, vì EP1 chưa có zh_end nên mẫu từng câu chỉ 2 s): 229 s (nhanh gấp 2.4 lần A), 0 câu trễ.
  - Mức giọng (phần có tiếng): A −13.4 dB, B −14.1 dB, C −21.8 dB → C nhỏ hơn ~8 dB so với nhạc nền.
- Run 46943904129 (chỉ C, thêm loudnorm từng câu): Dub OK (275 s, 1 câu trễ 0.41 s), bước lưu báo lỗi nhưng kết quả vẫn được commit. loudnorm KHÔNG nâng được mức (−21.6 dB, có lẽ câu quá ngắn) → lần sau dùng tăng âm cố định (+7 dB) + alimiter. Kết quả run 1 của C giữ ở out/ep1-test-b-run1.
- Ghi chú: mỗi lần push nhánh, GitHub tự tạo thêm 1 run "push" bị trễ (~1 phút sau dispatch); đã huỷ 2 run thừa (46939365507, 46947129306). Lần sau chỉ dùng push HOẶC dispatch, không cả hai.
- File nghe so sánh: đoạn 0–20 s, A/B/C nối liền (gửi người dùng).

**Đánh giá**: B (vieneu+vcline) là ứng viên tốt nhất cho Mr.sacred beast: nhịp giọng Việt tự nhiên hơn Edge (giọng gốc Bắc của VieNeu), vẫn đổi sang âm sắc nhân vật gốc, 0 câu trễ, nhanh hơn 15%. C nhanh nhất nhưng nhỏ tiếng và phụ thuộc mẫu giọng. Cần người dùng nghe xác nhận trước khi đưa vào main (thay 1 dòng `"vi": "vieneu+vcline"` + thêm `pip install vieneu==3.8.5` vào dub.yml).

**Lần sau nên thử**: (1) C với tăng âm +7 dB; (2) ghim `chatterbox-tts==0.1.7` (dự án đã ngừng); (3) FunClip/OpenShorts cắt Shorts; (4) zh_end từ ASR (mẫu giọng từng câu dài hơn → clone tốt hơn).

**Nguồn**: https://github.com/pnnbao97/VieNeu-TTS · https://github.com/QwenLM/Qwen3-ASR · https://github.com/modelscope/FunClip · https://github.com/mutonby/openshorts · https://huggingface.co/papers/2605.14894.md · https://www.resemble.ai/learn/models/chatterbox-multilingual

## 2026-12-03 (lượt 2) — Cân âm lượng giọng + phát hiện 2 lỗi trên main: Chatterbox EN đang tắt ngầm, ổ đĩa runner đầy

**Ưu tiên từ hội đồng khán giả** (out/teamtest/review_en.json trên main, overall TB 5.75): #1 nhạc nền lấn giọng, câu lúc to lúc nhỏ; #4 rè ở câu hét.

**Phát hiện**
1. Pocket TTS (Kyutai) — https://github.com/kyutai-labs/pocket-tts · https://huggingface.co/kyutai/pocket-tts · trọng số CC-BY-4.0 (repo gated, phải chấp nhận điều kiện), giấy phép mã không ghi trên README/card. CPU ~2.3–6× thời gian thực, clone giọng từ wav. KHÔNG có tiếng Việt (en/fr/de/pt/it/es/nl), KHÔNG có điều khiển cảm xúc → kém Chatterbox cho EN. Bỏ qua.
2. MOSS-TTS v1.5 (OpenMOSS, 05/2026) — https://huggingface.co/OpenMOSS-Team/MOSS-TTS-v1.5 · tin thứ cấp ghi Apache-2.0, clone giọng, hội thoại nhiều người; chưa rõ tiếng Việt, chưa có số liệu CPU. Đã thử họ MOSS-Nano (30/11, nói lan man). Chưa thử.
3. ffmpeg-normalize (https://github.com/slhck/ffmpeg-normalize, MIT) — chỉ chuẩn hoá cả file (EBU R128), không giải quyết từng câu ngắn → tự viết bằng volumedetect + alimiter.

**Thử nghiệm** (nhánh `improve/2026-12-03-voice-level`; tuỳ chọn mới `"level_voices": true` trong job.json: mỗi câu đưa về cùng mức −20 dB (giới hạn −10…+12 dB) + alimiter chống rè; nhạc nền 0.7 thay 0.85; ducking threshold 0.015 ratio 8. Lỗi đo → giữ câu cũ. Mặc định TẮT. dub.yml: lưu kết quả về đúng nhánh đã chạy (trước đây mọi nhánh đều push vào main!))
- Run 47049872395 (OK, ~35 phút): EN overall 5.9 (audio_mix 6.3) so với 5.75 (audio_mix 5.67) trên main; VI overall 5.9 (audio_mix 6.1, chưa có mốc VI cũ). 0 câu bị bỏ; EN 0 câu trễ, VI 1. Mức tăng mỗi câu EN 1.2–5.6 dB, VI 0.6–6.6 dB (trước đây chênh nhau tới ~5 dB).
- NHƯNG log cho thấy cả 34 câu EN rơi về Edge: "Could not import module 'LlamaModel'" + "torchvision has no attribute 'extension'" → bộ cài thêm của Team v3 (UTMOSv2/timm) kéo torchvision CUDA, làm hỏng transformers → Chatterbox EN và chấm UTMOSv2 tắt ngầm trên MAIN từ Team v3. (Mốc 5.75 là bản v2 còn Chatterbox → so sánh không cùng điều kiện.)
- Sửa: cài lại torchvision==0.21.0+cpu sau các công cụ phụ + bước in phiên bản + kiểm tra import.
- Run 47054685270 (THẤT BẠI): kiểm tra import đã OK ("voice check: chatterbox OK"), nhưng runner hết đĩa khi tải trọng số Chatterbox ("No space left on device") → EN vẫn rơi về Edge; rồi job chết vì Gemini trả hội đồng dạng list (`'list' object has no attribute 'get'` trong dub.py dòng ~591). EN overall lần này 5.0 — cùng cấu hình gần như lần 1 (5.9) → điểm hội đồng dao động ~±0.9 giữa 2 lần chạy, không đủ tin để so sánh chênh lệch nhỏ.
- Đã thêm (CHƯA chạy, commit [skip ci]): bước "Free disk space" (xoá dotnet/android/ghc/CodeQL) và reviewer chấp nhận câu trả lời dạng list.

**Merge**: CHƯA. Lượt 2 thất bại và điểm 5.0 < 5.9. Nhánh để nguyên (có jobs/teamtest + out/teamtest cần dọn trước khi merge: rm jobs/teamtest, `git checkout origin/main -- out/teamtest`).

**Lần sau nên thử (ưu tiên cao)**: chạy lại nhánh này 1 lần (đã có sửa torchvision + đĩa + reviewer) — xác nhận "voice check: chatterbox OK" và voices_used EN = chatterbox; nếu đạt thì merge (3 sửa lỗi này cứu main dù có bật level_voices hay không). Cân nhắc cho hội đồng temperature thấp hơn hoặc chấm 2 lần lấy trung bình để giảm nhiễu.

**Nguồn**: https://github.com/kyutai-labs/pocket-tts · https://huggingface.co/kyutai/pocket-tts · https://aiweekly.co/alerts/openmoss-ships-tts-v15-with-multi-speaker-cloning · https://github.com/slhck/ffmpeg-normalize

## 2026-12-04 — Sửa lỗi môi trường nhà máy (Chatterbox/VieNeu tắt ngầm, casting làm sập job): CHƯA merge

**Phát hiện**
1. YouTube (01/10/2026, TeamYouTube + Rene Ritchie) giảm phân phối cho kênh "chủ yếu tổng hợp/đăng lại video người khác không thay đổi đáng kể" (gắn với mục "scraped content" của chính sách spam). Bình luận, kể chuyện, biên tập riêng được tính là gốc; lồng tiếng/dịch KHÔNG được nhắc rõ; một nguồn (AndroidHeadlines) nói "automated voiceovers" bị phạt, nguồn khác (PPC Land) nói thuyết minh đơn thuần không đủ. → Cả 2 kênh nên thêm yếu tố riêng (lời dẫn/hook gốc, chỉnh sửa, Shorts gốc như "Short #1") và giữ bằng chứng giấy phép của đối tác. Nguồn: https://ppc.land/re-uploaded-shorts-lose-reach-as-youtube-favours-original-clips/ · https://www.androidheadlines.com/2026/10/youtube-cuts-reach-reuploaded-shorts-originality-push.html
2. ZeroTTS (zeroweight-ai) — https://huggingface.co/Pragmaticl/ZeroTTS · mã + trọng số MIT, tiếng Việt (+ chêm tiếng Anh), ONNX CPU RTF ~0.5, 202M. KHÔNG clone giọng (encoder chưa công bố), không điều khiển cảm xúc. Bộ benchmark CC-BY-NC (không áp dụng cho trọng số). Giá trị thấp lúc này (VieNeu đã clone được). Chưa thử.
3. VieNeu-TTS v3 Turbo — https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo · Apache-2.0, 48 kHz, clone 3–8 s, thẻ cảm xúc [cười] (thử nghiệm), ONNX CPU int8. Nhà máy đã cài vieneu 3.8.6 → có thể đang dùng; nên thử thẻ cảm xúc cho câu cao trào.
4. Khẩu hình: LatentSync 1.6 vẫn cần ~18 GB VRAM → không chạy CPU miễn phí. Bỏ qua.

**Thử nghiệm** (nhánh `improve/2026-12-04-voice-fix` từ main 833506a; chép các sửa của nhánh 03/12 voice-level + `level_voices:true` trong jobs/teamtest)
- Run 47173974169 (THẤT BẠI, ~32 phút): "voice check: chatterbox OK" (sửa torchvision + dọn đĩa đã hiệu quả: đĩa trống 30 GB). Nhưng dub.py chết Segmentation fault ở bước casting: tensorflow-cpu 2.22 (mới) biên dịch cho NumPy 2, nhà máy dùng NumPy 1.26 → inaSpeechSegmenter làm sập cả tiến trình. ⇒ MAIN HIỆN TẠI cũng sẽ sập ở mọi job "team" mới (cài tensorflow-cpu không ghim).
- Sửa: inaSpeechSegmenter chạy trong tiến trình con (sập → bỏ qua, dùng cao độ + phiếu của coach); ghim tensorflow-cpu==2.17.1.
- Run 47181426679 (xong, ~48 phút): không còn sập, ina chạy được (TF 2.17.1). NHƯNG TF 2.17 hạ protobuf → transformers lỗi "cannot import name 'runtime_version' from google.protobuf" → toàn bộ 68 câu EN+VI rơi về Edge. VI overall 5.0 (lần trước 5.9); EN hội đồng lỗi JSON (Gemini trả JSON hỏng) → không có điểm. 0 câu bỏ, EN 0 trễ, VI 1 trễ; tăng âm mỗi câu EN 1.2–5.3 dB.
- Đã chuẩn bị (CHƯA chạy, commit [skip ci] c2bf5f4): giữ protobuf trong ràng buộc + tensorflow-cpu==2.18.1. Lần sau: xoá out/teamtest/report.json trên nhánh để job chạy lại.

**Merge**: CHƯA — lượt 2 giọng rơi về Edge, điểm VI 5.0 < 5.9. Đã dùng 2/2 lượt hôm nay. Phút Actions tháng 12 tới sáng 04/12: ~650+ phút (run_duration), dùng nhanh.

**Lần sau nên thử (ưu tiên rất cao)**: chạy lại nhánh voice-fix (TF 2.18.1 + protobuf giữ nguyên + ina tiến trình con). Đạt khi log có "voice check: chatterbox OK", không có "fell back to edge", có "ina check". Nếu TF 2.18.1 vẫn lỗi → bỏ hẳn inaSpeechSegmenter (casting đã có cao độ + coach). Merge ngay khi đạt vì main đang hỏng. Cho reviewer thử lại 1 lần khi JSON hỏng.

**Nguồn**: https://ppc.land/re-uploaded-shorts-lose-reach-as-youtube-favours-original-clips/ · https://www.androidheadlines.com/2026/10/youtube-cuts-reach-reuploaded-shorts-originality-push.html · https://huggingface.co/Pragmaticl/ZeroTTS · https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo · https://news.creeta.com/en/open-source-lip-sync-models-2026/ · https://air.io/en/channel-protection/dubbed-and-translated-channels-when-youtube-calls-them-reused-content

## 2026-12-05 — ĐÃ MERGE sửa lỗi môi trường: Chatterbox (EN) + VieNeu (VI) chạy lại, hết sập casting, UTMOSv2 chạy CPU

**Ưu tiên từ hội đồng** (out/teamtest/review_vi.json lần trước, overall 5.0): nhạc nền át giọng, giọng như máy, thiếu ngắt nghỉ, Việt hoá chưa tự nhiên. Gốc rễ: main đang để giọng rơi về Edge + casting sập → sửa môi trường trước.

**Phát hiện**
1. YouTube Partner Program từ 01/02/2027 (Tubefilter 10/08/2026, eMarketer): người MỚI xin bật kiếm tiền cần 1.000 sub + 8.000 giờ xem/365 ngày HOẶC 20 triệu lượt xem Shorts/90 ngày (trước: 4.000 giờ / 10 triệu). Thành viên cũ được giữ. Muốn nhận tiền quảng cáo Shorts phải duy trì ≥10 triệu lượt xem Shorts/90 ngày. Chính sách "inauthentic content" nhắm nội dung rập khuôn không có sáng tạo của người; dùng AI có định hướng của người vẫn được. ⇒ Nếu 2 kênh chưa bật kiếm tiền, nên cố đạt mốc cũ TRƯỚC 01/02/2027; video dài (giờ xem) dễ hơn 20 triệu view Shorts. (Bài gốc blog.youtube chưa đọc được — số liệu từ 2 nguồn thứ cấp khớp nhau.) Nguồn: https://www.tubefilter.com/2026/08/10/youtube-partner-program-ad-eligibility-requirements-shorts/ · https://www.emarketer.com/content/youtube-s-creator-partner-rules-favor-scale-shorts-payouts-stricter · https://blog.youtube/news-and-events/youtube-partner-program-updates-2027-new-opportunities-earn/
2. pyautoflip (PyPI, bọc MediaPipe AutoFlip của Google, Apache-2.0) — tự cắt khung ngang→dọc theo vùng nổi bật, chạy CPU. Ứng viên cho Shorts dọc; chưa xác minh độ tin cậy/bám nhân vật hoạt hình. https://pypi.org/project/pyautoflip/
3. Không có TTS mới đáng thử hơn VieNeu/Chatterbox (đã xem lại Pocket TTS, ZONOS3, Viterbox, ViZipvoice — đều đã ghi hoặc kém hơn).

**Thử nghiệm** (nhánh `improve/2026-12-04-voice-fix`, gộp main mới; thêm: hội đồng thử lại 1 lần khi JSON hỏng; UTMOSv2 ép chạy CPU; concurrency dub theo từng nhánh)
- Run 47397485640: bị HUỶ sau 43 phút (lúc 19:13, không phải do mình — trùng lúc có run dub trên main; trước đây cả kho dùng chung 1 hàng đợi "dub"). Log cho thấy: "voice check: chatterbox OK", EN đã lồng xong bằng Chatterbox; tensorflow-cpu 2.18.1 không cài được (xung đột) → ina bỏ qua êm, không sập; UTMOSv2 lỗi "Torch not compiled with CUDA" → sửa ép CPU. Đã huỷ 1 run lab thừa trên nhánh (do merge main kéo theo file lab).
- Run 47406239551: THÀNH CÔNG (~67 phút, Dub 62 phút). EN: 100% Chatterbox clone + 2 câu cao trào Gemini TTS→VC; 0 câu bỏ, 3 câu trễ 0.43–0.5 s. VI: 100% VieNeu clone + 2 câu Gemini; 0 câu bỏ, 0 trễ. UTMOSv2 chấm được (MOS ~2.2–3.2/câu).
- Hội đồng: EN overall **6.17** (emotion 6.17, audio_mix 6.33) so với mốc main 5.75 và lần thử trước (không có điểm vì JSON hỏng); VI overall **5.8** so với lần thử trước 5.0 (và 5.9 ngày 03/12, trong mức nhiễu ±0.9).
- Trước khi merge: bỏ hẳn dòng cài tensorflow/inaSpeechSegmenter (mọi bản TF đều xung đột numpy/protobuf; casting dùng cao độ + phiếu coach), xoá jobs/teamtest, trả out/teamtest về bản main.

**Merge**: ĐÃ merge vào main (3a86537, [skip ci] để không tự chạy lại job thật sd1 đang chờ). Gồm: dọn đĩa runner, ghim torchvision CPU, giữ protobuf, bỏ TF, ina chạy tiến trình con, UTMOSv2 CPU, hội đồng chịu list/JSON hỏng, kết quả lưu đúng nhánh, concurrency theo nhánh, tuỳ chọn `"level_voices": true` (mặc định TẮT).
- Lưu ý: job.json sd1 trên main đang chờ (run main 47405658287 bị huỷ) — lần push main tới sẽ chạy nó với bản đã sửa.
- Phút Actions tháng 12: ~890 phút (tới sáng 05/12) + ~110 phút hôm nay ≈ 1.000/2.000. Từ giờ nên ≤1 lượt thử/ngày.

**Lần sau nên thử**: (1) bật `level_voices:true` mặc định cho job team (hội đồng vẫn kêu nhạc nền át giọng) — thử 1 lượt; (2) 3 câu EN trễ ~0.5 s: cho writer rút gọn khi rubberband < 0.85; (3) Shorts dọc: pyautoflip/OpenShorts/FunClip; (4) tốc độ: Dub 62 phút cho 90 s — EN Chatterbox chậm (~35 phút), cân nhắc chỉ dùng Chatterbox-VC trên giọng Edge cho câu thường.

## 2026-12-06 — GitHub Actions HẾT PHÚT (mọi run bị chặn từ 05/12 13:23 UTC) → chỉ nghiên cứu; chuẩn bị đường chạy dự phòng trên Kaggle

**Tình trạng**: 3 run gần nhất trên main (47524764178, 47524764134, 47525597201) thất bại 0 phút với chú thích "The job was not started because recent account payments have failed or your spending limit needs to be increased". Thời lượng run (wall-clock) 01–05/12 ≈ 2.380 phút (chưa tính job song song) → hết hạn mức ~$12 (~2.000 phút) của GitHub Free cho kho riêng tư. Hạn mức "reset at the start of each billing cycle" (ngày reset tuỳ tài khoản, không đọc được qua API từ đây). Hôm nay 0 lượt thử.

**Phát hiện**
1. GitHub Actions: runner chuẩn cho kho CÔNG KHAI miễn phí không giới hạn; kho riêng tư GitHub Free có $12/tháng (~2.000 phút Linux 2 nhân); không có phương thức thanh toán → bị chặn khi dùng hết. Đổi kho sang công khai sẽ hết giới hạn nhưng lộ video/kết quả của đối tác → không khuyên. Nguồn: https://docs.github.com/en/billing/concepts/product-billing/github-actions
2. Kaggle Notebooks: phiên CPU/GPU tối đa 12 giờ, GPU T4/P100 ~30 giờ/tuần (con số lấy từ trang cài đặt tài khoản, Kaggle không công bố chính thức), cần xác minh SĐT để bật GPU/Internet; Secrets add-on giữ key. Chạy được từ Safari (Save & Run All chạy nền). → Đường dự phòng tốt nhất khi Actions hết phút; GPU còn mở đường cho khẩu hình/nâng nét sau này. Nguồn: https://gpuperhour.com/blog/free-cloud-gpus-and-credits · https://aicreditmart.com/ai-credits-providers/kaggle-free-gpu-tpu-30-hours-week-access-guide-2026/
3. Khác: Colab free (≤12 giờ, không công bố hạn mức, phải giữ tab); HF ZeroGPU chỉ 5 phút GPU/ngày cho tài khoản free (chỉ hợp demo); Lightning AI free 1 Studio, restart 4 giờ. Kém tiện hơn Kaggle.

**Việc đã làm** (nhánh `improve/2026-12-06-kaggle-runner`, commit 97e8f74 [skip ci], CHƯA chạy thử vì shell không có internet ngoài GitHub và Actions bị chặn)
- `kaggle/run_factory.py`: đọc key từ Kaggle Secrets (không in), clone thưa + một phần (kho ~8 GB) chỉ scripts/docs + tập cần làm, dựng venv Python 3.11 + torch 2.6 CPU giống dub.yml (tách khỏi numpy 2/tensorflow sẵn có của Kaggle), lồng mọi tập chưa có report.json (bỏ "hold"), pack_out rồi push kết quả về nhánh với [skip ci].
- `kaggle/README.md`: hướng dẫn tiếng Việt cho iPhone (token fine-grained chỉ kho này, Contents RW; ô code 5 dòng tải script từ kho).
- Rủi ro chưa kiểm: phiên bản Python/apt của ảnh Kaggle, `uv` tải Python 3.11, cài vieneu/chatterbox trong venv.

**Merge**: CHƯA (chưa có lượt thử nào; điểm hội đồng không đổi vì không chạy). Có thể merge an toàn sau khi người dùng chạy thử 1 lần (file mới, không đụng pipeline).

**Lần sau nên thử**: (1) khi Actions reset: bật `level_voices:true` cho job team (1 lượt); (2) nếu người dùng đã cài Kaggle: đọc log notebook đầu tiên, sửa lỗi cài; thử bật GPU T4 cho Chatterbox (đổi device="cpu" → tự chọn cuda) để rút ngắn ~35 phút EN; (3) Shorts dọc (pyautoflip/FunClip).

## 2026-12-07 — ĐÃ MERGE tuỳ chọn `smart_mix` (giảm nhạc nền đúng dải tiếng nói) + thước đo khách quan `speech_clarity`

**Tình trạng**: kho đã chuyển CÔNG KHAI (06/12, phiên khác) → GitHub Actions không còn giới hạn phút. Run sq1 trên main 06/12 OK.

**Ưu tiên từ hội đồng**: lần đầu tiên trong mọi review (sq1 6.9, sd2 6.42, teamtest) top_fixes #1 đều là "nhạc nền/tiếng động át giọng".

**Phát hiện**
1. V-TTS / valtec-tts (https://github.com/tronghieuit/v-tts) — TTS tiếng Việt nhẹ, clone 3–10 s, CPU RTF 0.24–0.48. Giấy phép CC BY-NC 4.0 → BỎ (không dùng thương mại).
2. Audio8-TTS (Edge0) — bản 0.1B ONNX CPU: giấy phép cộng đồng (miễn phí thương mại cho doanh thu < 2 triệu USD), 11 ngôn ngữ, KHÔNG tiếng Việt, không điều khiển cảm xúc. Bản 0.6B "Realistic Air" Apache-2.0 có tiếng Việt nhưng CER 28% và cần GPU CUDA → BỎ. https://huggingface.co/Edge0/audio8-TTS-0.1B-ONNX-INT8 · https://explainx.ai/blog/edge0-audio8-tts-realistic-air-0-6b-open-voice-cloning-23-languages-apache-2-0-2026
3. API miễn phí (free-llm.com, 11/2026, nguồn thứ cấp): từ 01/12 Google chuyển gemini-2.5-flash → 3.5 Flash-Lite; Mistral bỏ gói miễn phí; OpenRouter thêm/bớt vài model :free. Nhà máy dùng gemini-3.5-flash/-lite, 3.8-flash-tts → không bị ảnh hưởng (sq1 06/12 chạy OK). https://free-llm.com/guides/free-llm-apis-november-2026-what-changed
4. YouTube (TechCrunch 23/09/2026): Ask Studio (AI góp ý tiêu đề/thumbnail), Dynamic Thumbnails (tải nhiều thumbnail, YouTube tự chọn); A/B 3 bản cắt Shorts từ 2027; lồng tiếng tự động chỉ cho livestream (thí điểm 2027). https://techcrunch.com/2026/09/23/youtube-adds-new-creator-tools-like-video-a-b-testing-dynamic-thumbnails-and-live-dubbing/

**Thử nghiệm** (nhánh `improve/2026-12-07-smart-mix`)
- `"smart_mix": true` trong job.json: nhạc nền nén nhẹ đỉnh (acompressor), tách 3 dải bằng acrossover (300 Hz / 4 kHz); dải giữa (nơi có tiếng nói) bị ép mạnh khi có thoại (ratio 16), dải trầm/cao ép nhẹ → giữ không khí trận đánh mà vẫn nghe rõ lời. Lỗi → tự về cách trộn cũ. Mặc định TẮT.
- `speech_clarity` trong report.json (mọi job): chênh lệch dB giữa giọng và nền trong dải 300–4000 Hz ở từng câu (median, 10% tệ nhất, số câu < 6 dB); khi bật smart_mix còn đo luôn cách cũ để so sánh.
- Thử cục bộ (nhiễu hồng tổng hợp): dải tiếng nói +4.4 dB so với cách cũ.
- Run 47685150632 (OK, ~62 phút, jobs/teamtest + level_voices + smart_mix; run 47685121275 tự huỷ để thêm phép đo): EN 100% Chatterbox, VI 100% VieNeu, 0 câu bỏ, EN 2 câu trễ, VI 0. Không lỗi mới trong log.
  - Hội đồng: EN overall **6.33** (trước 6.17; audio_mix 6.92 vs 6.33), VI **5.7** (trước 5.8; audio_mix 5.8). Trung bình 6.02 vs 5.99 → đạt.
  - speech_clarity: EN median 33.6 dB (cách cũ 33.3), VI 32.8 (cũ 32.3), 10% tệ nhất VI 26.7 (cũ 25.4); 0 câu dưới 6 dB.
- **Phát hiện quan trọng**: trên đoạn 90 s này, nền đã nhỏ hơn giọng ~33 dB trong dải tiếng nói (tách giọng xoá gần hết tiếng gốc quanh thoại) mà hội đồng VẪN kêu "giảm nhạc nền". ⇒ Lời phàn nàn này của hội đồng Gemini có thể là "câu mặc định", không phản ánh đo đạc. Điểm thấp thật sự: voice_match (EN 5.75, VI 5.3) và emotion (5.8–6.2).

**Merge**: ĐÃ merge vào main (0833a0b, [skip ci]). Chỉ đổi scripts/dub.py; không đụng out/ jobs/ tập thật.

**Lần sau nên thử**: (1) đọc speech_clarity của tập thật kế tiếp (có cảnh đánh nhau) — nếu có câu < 10 dB thì bật smart_mix cho tập đó; (2) chuyển trọng tâm sang voice_match/emotion: mẫu giọng clone quá ngắn (log: "Reference audio is only 0.8 s") → ghép nhiều câu cùng nhân vật thành mẫu 3–8 s; (3) sửa prompt hội đồng: đưa số speech_clarity cho reviewer để nó không phàn nàn chung chung; (4) Shorts dọc (pyautoflip/FunClip).

## 2026-12-08 — Thử gộp "nhân vật tí hon" để mẫu giọng clone dài hơn: KHÔNG đạt; phát hiện lỗi làm đầy ổ đĩa ở phép đo speech_clarity (đã sửa, chưa merge)

**Ưu tiên**: hội đồng 07/12 chấm thấp nhất voice_match (EN 5.75, VI 5.3); log có "Reference audio is only 0.8 s".

**Phát hiện**
1. KorvaTTS (dogenthq) — https://huggingface.co/dogenthq/KorvaTTS · Apache-2.0 (mã phỏng theo Supertonic MIT), tiếng Việt + chêm tiếng Anh, ONNX CPU, ~99M. KHÔNG clone giọng (10 giọng có sẵn), không điều khiển cảm xúc → kém VieNeu cho lồng tiếng. Bỏ qua.
2. OmniVoice-Vietnamese (termanteus) — https://huggingface.co/termanteus/omnivoice-vietnamese · clone zero-shot (cần ref_text), 0.6B; giấy phép trọng số không ghi, dữ liệu huấn luyện CC-BY-NC-SA ("research only"), ví dụ chỉ CUDA → BỎ.
3. Xoá phụ đề cứng: vẫn là video-subtitle-remover (đã thử 28/11). Không có gì mới.

**Thử nghiệm** (nhánh `improve/2026-12-08-ref-merge`; tuỳ chọn `"team": {"min_ref_sec": 3}`: cụm người nói có < 3 s thoại được gộp vào nhân vật gần nhất nếu khoảng cách embedding ≤ 0.8 và cao độ lệch ≤ 45 Hz; report thêm `ref_sec`; mặc định TẮT; lỗi → giữ cụm cũ)
- Run 47890212507 (THẤT BẠI): gộp chạy đúng ("merged tiny speaker 2 (0.8s, f0 224) into 0 (cos dist 0.70, f0 198)") nhưng ghi team.json lỗi int64 → sửa int().
- Run 47896323385 (THẤT BẠI sau 85 phút): EN xong (100% Chatterbox), hội đồng EN overall **5.42** (voice_match 5.25) — THẤP HƠN lần trước 6.33 (voice_match 5.75). VI: lồng xong nhưng phép đo `speech_clarity` (thêm 07/12) chạy 32 phút, ghi ~100 GB → hết đĩa runner → không ghép được video VI. Cảnh báo "Reference audio is only 0.8 s" vẫn còn (câu 22 VI) → không đến từ mẫu nhân vật; có thể VieNeu tự cắt lặng mẫu.
- Đánh giá: gộp làm một nhân vật nữ mất giọng riêng (hội đồng kêu "khó phân biệt nhân vật"); điểm giảm 0.9 (đúng biên nhiễu) nhưng không có dấu hiệu tốt hơn → KHÔNG merge, giữ nhánh.

**Sửa lỗi quan trọng** (nhánh `improve/2026-12-08-clarity-timeout`, commit fd9d8f0 [skip ci], CHƯA chạy): `speech_clarity` thêm giới hạn `-t <thời lượng>` cho từng đầu ra, timeout max(300 s, 4×thời lượng), xoá file .raw sau khi đo. Thử cục bộ: luồng apad vô hạn dừng đúng 8 s. Lỗi này nằm trên MAIN (07/12) và có thể làm hỏng tập thật dài → cần chạy thử 1 lượt rồi merge sớm.

**Merge**: CHƯA (cả 2). Đã dùng 2/2 lượt hôm nay.

**Lần sau nên thử (ưu tiên cao nhất)**: chạy `improve/2026-12-08-clarity-timeout` với jobs/teamtest (level_voices + smart_mix) → nếu xong cả EN+VI, không lỗi, điểm ≥ ~5.9 thì merge ngay. Sau đó: tìm nguồn cảnh báo 0.8 s trong VieNeu (in độ dài mẫu trước khi gọi); voice_match: thử mẫu nhân vật chọn câu "sạch" nhất theo UTMOSv2 thay vì câu dài nhất.

## 2026-12-09 — ĐÃ MERGE sửa lỗi `speech_clarity` làm đầy ổ đĩa (phép đo có giới hạn thời lượng + timeout + xoá file tạm)

**Ưu tiên**: lỗi trên main từ 07/12 (phép đo `speech_clarity` có lần chạy 32 phút, ghi ~100 GB, làm hỏng ghép video VI) — có thể làm sập tập thật dài.

**Phát hiện**
1. Qwen3-TTS-12Hz-1.7B-Vi (beyoru) — https://huggingface.co/beyoru/Qwen3-TTS-12Hz-1.7B-Vi · Apache-2.0 (kế thừa Qwen3-TTS Base), tiếng Việt + Anh, clone zero-shot vài giây mẫu (có chế độ chỉ x-vector, không cần ref_text). Thẻ model chỉ có ví dụ CUDA + flash-attention, ~2B tham số, không ghi tốc độ CPU, không điều khiển cảm xúc. Ứng viên đáng thử nếu có GPU (Kaggle T4); trên CPU runner GitHub có lẽ quá chậm. Chưa thử.
2. danhcao/v-omnivoice — https://huggingface.co/danhcao/v-omnivoice · Apache-2.0 nhưng bộ mã hoá âm thanh theo "Boson Higgs Audio 2 Community License" (giấy phép riêng), dữ liệu huấn luyện không ghi giấy phép; 0.6B, clone 3–10 s, ví dụ chỉ CUDA, không cảm xúc. → Giấy phép không rõ ràng cho phần tạo nội dung → BỎ.
3. qwen3-tts (gabriele-mastrapasqua) — https://github.com/gabriele-mastrapasqua/qwen3-tts · MIT, engine C chạy CPU cho Qwen3-TTS (0.6B int8 RTF ~0.7 trên M1), có --emotion/--instruct cho 1.7B. Không có tiếng Việt (10 ngôn ngữ gốc) → có thể dùng cho EN có cảm xúc thay Chatterbox (dự án đã ngừng). Chưa thử; giấy phép trọng số Qwen3-TTS cần xác minh.
4. Xoá phụ đề cứng: không có gì mới ngoài video-subtitle-remover.

**Thử nghiệm** (nhánh `improve/2026-12-09-clarity-fix` = main d13cd8d + commit sửa của nhánh 08/12; jobs/teamtest với level_voices + smart_mix, cùng cấu hình 07/12)
- Run 48129962621: THÀNH CÔNG (~41 phút tổng, Dub 34 phút — nhanh hơn 62 phút ngày 07/12). EN 100% Chatterbox clone, VI 100% VieNeu clone, 0 câu bỏ, EN 1 câu trễ, VI 0. Không có lỗi mới trong log (chỉ cảnh báo cũ: ina bỏ qua, "Reference audio 0.7–0.8 s" ở 2 câu VI của nhân vật chỉ có 1 câu).
- speech_clarity đo xong cả 2 ngôn ngữ, không đầy đĩa: EN median 35.3 dB (cách cũ 34.5), VI 33.3 (cũ 33.7), 10% tệ nhất VI 28.8 (cũ 27.3).
- Hội đồng: EN overall **6.0** (lần thử trước 08/12: 5.42; 07/12: 6.33), VI **5.4** (07/12: 5.7; 08/12 không có). Sửa lỗi này không đổi âm thanh nên chênh lệch là nhiễu của hội đồng (±0.9 như đã ghi). So với lần thử trước liền kề (08/12, EN 5.42) là cao hơn → đạt điều kiện.

**Merge**: ĐÃ merge vào main (11e833b, [skip ci]); chỉ đổi scripts/dub.py; đã xoá jobs/teamtest và trả out/teamtest về bản main trước khi merge. Hôm nay dùng 1/2 lượt.

**Lần sau nên thử**: (1) câu của nhân vật chỉ có 1 câu (mẫu 0.7–0.8 s): VI dùng giọng VieNeu có sẵn cùng giới tính + Chatterbox-VC sang mẫu gốc (giống "vieneu+vcline" đã thắng 03/12) thay vì clone mẫu quá ngắn; (2) hội đồng nhiễu lớn → chấm 2 lần lấy trung bình hoặc temperature thấp; (3) Qwen3-TTS-Vi trên Kaggle GPU; (4) Shorts dọc (pyautoflip/FunClip).

**Nguồn**: https://huggingface.co/beyoru/Qwen3-TTS-12Hz-1.7B-Vi · https://huggingface.co/danhcao/v-omnivoice · https://github.com/gabriele-mastrapasqua/qwen3-tts · https://github.com/YaoFANGUK/video-subtitle-remover

## 2026-12-10 — Thử "giọng mẫu quá ngắn → giọng VieNeu có sẵn + đổi giọng (VC)" và "hội đồng chấm 2 lần lấy trung bình": chạy OK nhưng điểm thấp hơn 0.15 → CHƯA merge

**Ưu tiên**: việc (1) và (2) của "lần sau nên thử" 09/12; top_fixes các tập thật (sd1, sd2, sq1) vẫn lặp "nhạc nền át giọng", "thiếu ngắt nghỉ", "phân vai rõ hơn".

**Phát hiện**
1. GLM-TTS (zai-org) — https://github.com/zai-org/GLM-TTS · mã Apache-2.0, giấy phép trọng số chưa rõ, clone 3–10 s, điều khiển cảm xúc bằng RL; chỉ Trung + Anh, chỉ có hướng dẫn GPU/NPU → BỎ (không tiếng Việt, không CPU).
2. VietNormalizer — https://arxiv.org/pdf/2603.04145 (pip `vietnormalizer`, MIT, không phụ thuộc) · chuẩn hoá số, ngày giờ, tiền, %, viết tắt, từ mượn tiếng Anh sang cách đọc Việt (theo từ điển CSV). Có thể giúp lỗi "nuốt chữ/đọc sai thuật ngữ"; cần kiểm VieNeu đã tự chuẩn hoá chưa. Chưa thử.
3. Không có TTS tiếng Việt/Anh mới đáng thử hơn VieNeu/Chatterbox; không có tin YouTube Shorts mới ngoài thay đổi YPP 01/02/2027 (đã ghi 05/12).

**Thử nghiệm** (nhánh `improve/2026-12-10-short-ref` từ main 11e833b)
- `"team": {"short_ref_sec": 1.5}`: nhân vật có mẫu giọng < 1.5 s → VI đọc bằng giọng VieNeu có sẵn cùng giới (nam "Phạm Tuyên", nữ "Quỳnh Anh", đổi được qua `short_ref_presets`) rồi Chatterbox-VC sang mẫu gốc; lỗi → clone như cũ. Mặc định TẮT.
- `"team": {"review_passes": 2}`: hội đồng chấm N lần độc lập, lấy trung bình điểm, gộp top_fixes (lưu `averages_by_pass`). `"review_facts": true` (mặc định tắt, KHÔNG bật trong lượt thử để điểm so sánh được): đưa số đo speech_clarity cho hội đồng.
- Run 48372917822: THÀNH CÔNG (~55 phút, Dub 46 phút). EN 100% Chatterbox, VI VieNeu + 1 câu (line22) dùng preset→VC; cảnh báo "Reference audio is only 0.8 s" đã hết. 0 câu bỏ, 0 câu trễ cả 2 ngôn ngữ (09/12: EN 1 câu trễ). Không lỗi mới (chỉ ina bỏ qua như cũ).
- speech_clarity: EN median 35.0 dB, VI 33.0 dB (09/12: 35.3 / 33.3).
- Hội đồng (trung bình 2 lần): EN **5.95** (09/12: 6.0), VI **5.15** (09/12: 5.4). Trung bình 5.55 < 5.7 → KHÔNG ĐẠT điều kiện merge.
- Bằng chứng nhiễu: cùng một bản âm thanh, 2 lần chấm VI voice_match 5.4 vs 4.8, overall 5.3 vs 5.0. Chỉ 1/34 câu VI thay đổi nên mức giảm 0.25 gần như chắc chắn là nhiễu, nhưng theo quy tắc vẫn không merge.

**Merge**: CHƯA. Hôm nay dùng 1/2 lượt.

**Lần sau nên thử**: (1) merge riêng phần `review_passes` (không đổi âm thanh, giảm nhiễu) sau khi có thêm 1 lượt; đặt mặc định 2 cho mọi job team; (2) ba lần top_fixes VI nêu "nói chậm, có khoảng ngắt" + "phát âm hỏi/ngã" → thử VietNormalizer trước VieNeu và thêm ngắt 150 ms sau dấu phẩy; (3) Qwen3-TTS-Vi trên Kaggle GPU; (4) Shorts dọc (pyautoflip/FunClip).

**Nguồn**: https://github.com/zai-org/GLM-TTS · https://arxiv.org/pdf/2603.04145 · https://github.com/pnnbao97/VieNeu-TTS

## 2026-12-11 — ĐÃ MERGE: VieNeu "cười/thở dài" theo cảm xúc (`vi_nonverbal`, mặc định TẮT) + hội đồng chấm N lần lấy trung bình (`review_passes`)

**Ưu tiên**: cảm xúc (ưu tiên số 1 của người dùng); top_fixes sq2 (05/12→10/12): "tăng sắc thái cảm xúc", "phát âm", "lướt chữ". Việc (1) và (2) của "lần sau nên thử" 10/12.

**Phát hiện**
1. VieNeu-TTS v3 Turbo có thẻ phi ngôn ngữ thử nghiệm `[cười]`, `[thở dài]`, `[hắng giọng]` viết thẳng vào câu (Apache-2.0; v4 đóng, chỉ qua API vieneu.io). https://github.com/pnnbao97/VieNeu-TTS
   - Lab run 48615393636 (lab/vieneu_tags.py, kết quả lab/out/vieneu_tags/result.json): thẻ KHÔNG bị đọc thành chữ (Whisper không nghe thấy "cười"; `[thở dài]` ra tiếng thở, Whisper ghi "Xai."), mỗi thẻ thêm ~0.64 s. Thẻ giữa câu cũng không bị đọc.
   - VieNeu đã tự chuẩn hoá số (dùng sea-g2p): "Năm 2026… 99%… 3 ngày" đọc đúng ⇒ **VietNormalizer (MIT) không cần** — bỏ.
2. ZeroTTS (zeroweight-ai; bản sao danhcao/Pragmaticl) — TTS tiếng Việt ONNX CPU 202M, MIT, RTF 0.5 CPU, nhưng "Voice cloning is not available in this release", không cảm xúc → BỎ. https://huggingface.co/danhcao/ZeroTTS
3. Tin YouTube: không có gì mới ngoài thay đổi YPP 2027 (đã ghi).

**Thử nghiệm** (nhánh `improve/2026-12-11-vieneu-tags` từ main c3712ce)
- `"team": {"vi_nonverbal": true}`: câu VI có cảm xúc smug/sarcastic/happy (cường độ ≥ 0.6) → thêm `[cười]`; sad (≥ 0.4) → `[thở dài]`; tối đa `nonverbal_limit` (12) câu/tập; lỗi → đọc câu thường. Ghi `lineN_nonverbal` vào report.
- `"team": {"review_passes": 2}` (lấy từ nhánh 10/12, không đổi âm thanh): chấm 2 lần độc lập, trung bình điểm, gộp top_fixes; `review_facts` (tắt).
- Run 48619223207 (jobs/teamtest + level_voices + smart_mix + review_passes 2 + vi_nonverbal): THÀNH CÔNG, ~67 phút (Dub 60 phút). EN 100% Chatterbox, VI VieNeu; 2 câu VI có `[cười]` (line4, line19). 0 câu bỏ; 1 câu trễ mỗi ngôn ngữ (line27, 0.34/0.41 s — không phải câu có thẻ). Log: không lỗi mới (chỉ ina bỏ qua, "Reference audio 0.7–0.8 s" như cũ).
- speech_clarity: EN median 33.4 dB, VI 33.6 dB, 0 câu < 6 dB.
- Hội đồng (TB 2 lần): EN **6.35** (10/12: 5.95), VI **5.15** (10/12: 5.15; emotion 5.1). TB 5.75 ≥ 5.55 → ĐẠT. Thành thật: EN không bị thay đổi nên +0.4 là nhiễu; VI chỉ 2 câu đổi → chưa chứng minh được thẻ cười làm tăng điểm cảm xúc.

**Merge**: ĐÃ merge vào main (30a4fce, [skip ci]): scripts/dub.py, team/voices.py, team/reviewer.py + lab/vieneu_tags.py, lab/out/vieneu_tags/result.json. Đã xoá jobs/teamtest, trả out/teamtest và lab.yml về bản main. Cả 2 tuỳ chọn mặc định TẮT; muốn dùng cho tập thật thêm vào job.json `"team": {..., "vi_nonverbal": true, "review_passes": 2}`. Hôm nay dùng 1/2 lượt dub.

**Lần sau nên thử**: (1) đo trên tập thật dài (sq3) có bật vi_nonverbal — xem số câu có thẻ và điểm emotion VI; (2) VI vẫn thấp nhất ở voice_match (4.9) → thử chọn mẫu clone theo UTMOSv2/độ sạch thay vì câu dài nhất; (3) writer: để LLM tự chèn `[cười]`/`[thở dài]` đúng chỗ thay vì luật theo cảm xúc; (4) Shorts dọc (pyautoflip/FunClip).

**Nguồn**: https://github.com/pnnbao97/VieNeu-TTS · https://huggingface.co/danhcao/ZeroTTS · https://pypi.org/project/vietnormalizer/

## 2026-12-12 — ĐÃ MERGE: `stem_duck` cho kiểu lồng tiếng giữ âm thanh gốc (keep_original) — giọng Trung tách riêng và hạ ~20 dB khi giọng Việt nói

**Ưu tiên**: top_fixes của các tập thật sq1/sq2 (kênh Việt) đứng đầu lần nào cũng là "nhạc nền/âm thanh gốc át giọng thoại". Phát hiện: tập thật sq dùng `keep_original` (giữ nguyên tiếng gốc, kể cả giọng Trung) với cách hạ âm cả khối (threshold 0.03, ratio 5) — các cải tiến smart_mix/level_voices trước đây KHÔNG áp dụng cho đường này. Thêm nữa, ở keep_original, phân vai/nghe cảm xúc/căn khẩu hình/mẫu clone đều dùng bản trộn có nhạc.

**Phát hiện (nghiên cứu)**
1. ViZipvoice (anphunl) — https://huggingface.co/anphunl/ViZipvoice · Apache-2.0 (tinh chỉnh từ k2-fsa/ZipVoice), ~6500 giờ Việt + 500 giờ Anh, clone zero-shot (cần mẫu + lời mẫu), không điều khiển cảm xúc, không ghi tốc độ CPU. Ứng viên đáng thử so với VieNeu (lab riêng). Chưa thử.
2. V-TTS (tronghieuit) — https://github.com/tronghieuit/valtec-tts · CC BY-NC 4.0 → BỎ (NC).
3. NeuTTS-2e (Neuphonic, bản sao ngoctham) — https://huggingface.co/ngoctham/neutts-2e · tiếng Anh, 6 cảm xúc, chạy CPU, nhưng chỉ 4 giọng cố định (không clone), giấy phép "other" → BỎ.

**Thử nghiệm** (nhánh `improve/2026-12-12-stem-duck` từ main 30a4fce)
- `"stem_duck": true` (chỉ khi `keep_original`): BS-RoFormer tách tiếng gốc thành nhạc/SFX + giọng gốc; nhạc hạ nhẹ (ratio 4), giọng gốc hạ mạnh (threshold 0.004, ratio 20, ~-20 dB) chỉ khi có giọng lồng, ngoài lúc đó nghe nguyên bản. `stem_clean_refs` (mặc định bật khi stem_duck chạy): phân vai, nghe cảm xúc, cửa sổ khẩu hình, mẫu clone dùng giọng đã tách sạch. Lỗi tách/trộn → về cách cũ (orig.wav). report ghi `mix: "stem_duck"` + `speech_clarity.classic_would_be`.
- jobs/teamtest chỉ VI, keep_original + stem_duck + level_voices + review_passes 2.
- Run 48847196563 (chưa có stem_clean_refs): THÀNH CÔNG ~33 phút. speech_clarity VI median **20.0 dB** (cách cũ trên cùng câu: **2.7 dB**), câu < 6 dB: 5/34 (cũ 27/34). Hội đồng VI overall **5.38** (lần thử trước 11/12: VI 5.15).
- Run 48855210516 (+ stem_clean_refs): THÀNH CÔNG ~38 phút. clarity median **19.9 dB** (cũ 3.2), 10% tệ nhất 6.8 dB (cũ 0.5), câu < 6 dB 3/34 (cũ 26/34); 0 câu bỏ, 0 câu trễ (run trước 1); UTMOSv2 TB 2.33 (run trước 2.13). Hội đồng VI overall **5.50** (2 lần: 5.6/5.4; emotion 5.45, voice_match 5.35, audio_mix 5.65). Không lỗi mới (chỉ ina bỏ qua, "Reference audio 0.8 s", cảnh báo mel của Chatterbox-VC).
- Lab A/B trên tập thật sq2 (lab/stem_duck_ab.py, chỉ đọc jobs/sq2 + out/sq2): BỊ TREO ở bước tách giọng (pip kéo torch 2.15 bản CUDA thay vì pin như dub.yml) → huỷ sau ~100 phút, không có kết quả. Lần sau: cài audio-separator với `-c` ràng buộc torch 2.6 CPU như dub.yml.

**Merge**: ĐÃ merge vào main (b0dc1b4, [skip ci]): scripts/dub.py + lab/stem_duck_ab.py. Đã xoá jobs/teamtest, trả out/teamtest và lab.yml về bản main. Mặc định TẮT; muốn dùng cho tập thật kiểu sq thêm vào job.json `"stem_duck": true` (âm thanh gốc vẫn giữ, chỉ giọng Trung nhỏ đi khi có lời Việt). Hôm nay dùng 2/2 lượt dub (+1 lab hỏng ~100 phút). Phút Actions từ 06/12 ước ~700/2000.

**Lần sau nên thử**: (1) chạy lại lab A/B sq2 (đã sửa cài đặt) để có điểm hội đồng trên tập thật; (2) ViZipvoice vs VieNeu trong lab (giọng Bắc, cảm xúc, tốc độ CPU); (3) writer tự chèn `[cười]`/`[thở dài]`; (4) Shorts dọc.

**Nguồn**: https://huggingface.co/anphunl/ViZipvoice · https://github.com/tronghieuit/valtec-tts · https://huggingface.co/ngoctham/neutts-2e · https://github.com/nomadkaraoke/python-audio-separator
