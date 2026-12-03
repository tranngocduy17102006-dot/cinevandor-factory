"""Original Short #1 'Lò Đan Của Ta Là Lò Vi Sóng' - voice lines only (Gemini TTS, edge-tts fallback)."""
import json, sys, subprocess
from pathlib import Path
sys.path.insert(0, "scripts/team")
import ai

OUT = Path("lab/out/micro"); OUT.mkdir(parents=True, exist_ok=True)
STYLE = "Đọc bằng tiếng Việt giọng Hà Nội, {s}: "
LINES = [
  ("l0", "Puck",   "nam thanh niên, giọng tự mãn, hơi khinh khỉnh, nhấn mạnh hai chữ 'ba phút'", "Cả tông môn luyện đan ba năm. Còn tao à? Ba phút."),
  ("l1", "Fenrir", "ông lão trưởng lão, giọng trầm, uy nghiêm rồi quát to giận dữ", "Đan dược phải luyện bốn mươi chín ngày! Kẻ nào nóng vội... sẽ nổ tan xác!"),
  ("l2", "Puck",   "nam thanh niên thì thầm lén lút, tinh nghịch", "Suỵt... chế độ rã đông."),
  ("l3", "Puck",   "nam thanh niên ngơ ngác, ngạc nhiên thật sự", "Ủa... chín rồi à?"),
  ("l4", "Fenrir", "ông lão sửng sốt tột độ, run rẩy rồi hét lên kính phục", "Thần... thần khí thượng cổ!!!"),
  ("l5", "Aoede",  "con mèo béo lười biếng, giọng nhõng nhẽo, kéo dài chữ đầu", "Meooo... hâm thêm ba mươi giây nữa đi."),
  ("l6", "Puck",   "nam thanh niên mặt đơ, giọng chán nản sau khi bị nổ, ho nhẹ", "Khụ... quên bỏ cái thìa ra."),
  ("l7", "Puck",   "giọng hào hứng như người dẫn chuyện, mời gọi", "Tập sau: nồi cơm điện thần thánh. Nhớ đăng ký nha!"),
]
EDGE = {"Puck": "vi-VN-NamMinhNeural", "Fenrir": "vi-VN-NamMinhNeural", "Aoede": "vi-VN-HoaiMyNeural"}
log = {}
for key, voice, style, text in LINES:
    dest = OUT / f"{key}.wav"
    try:
        ai.gemini_tts(STYLE.format(s=style) + text, voice, dest)
        log[key] = "gemini:" + voice
    except Exception as e:
        print(key, "gemini failed:", e)
        subprocess.run(["pip", "install", "-q", "edge-tts"], check=True)
        mp3 = OUT / f"{key}.mp3"
        subprocess.run(["edge-tts", "--voice", EDGE[voice], "--text", text, "--write-media", str(mp3)], check=True)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(mp3), str(dest)], check=True); mp3.unlink()
        log[key] = "edge:" + EDGE[voice]
    print(key, log[key])
(OUT / "log.json").write_text(json.dumps(log, indent=1))
