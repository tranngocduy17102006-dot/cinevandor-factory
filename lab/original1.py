"""Original Short #1 'Lò Đan Của Ta Là Lò Vi Sóng' - voice lines only (Gemini TTS, edge-tts fallback)."""
import json, sys, subprocess
from pathlib import Path
sys.path.insert(0, "scripts/team")
import ai

OUT = Path("lab/out/micro"); OUT.mkdir(parents=True, exist_ok=True)
LINES = [
  ("l0", "Puck",   "smug and cocky young man, stressing 'ba phút'", "Cả tông môn luyện đan ba năm. Còn tao à? Ba phút."),
  ("l1", "Fenrir", "stern old sect elder, deep solemn voice, then shouting angrily", "Đan dược phải luyện bốn mươi chín ngày! Kẻ nào nóng vội... sẽ nổ tan xác!"),
  ("l2", "Puck",   "whispering sneakily and mischievously", "Suỵt... chế độ rã đông."),
  ("l3", "Puck",   "genuinely surprised and confused", "Ủa... chín rồi à?"),
  ("l4", "Fenrir", "old man in total shock, trembling, then screaming in awe", "Thần... thần khí thượng cổ!!!"),
  ("l5", "Aoede",  "lazy spoiled fat cat, whiny, stretching the first word", "Meooo... hâm thêm ba mươi giây nữa đi."),
  ("l6", "Puck",   "deadpan and defeated right after an explosion, with a small cough", "Khụ... quên bỏ cái thìa ra."),
  ("l7", "Puck",   "excited friendly narrator", "Tập sau: nồi cơm điện thần thánh. Nhớ đăng ký nha!"),
]
EDGE = {"Puck": "vi-VN-NamMinhNeural", "Fenrir": "vi-VN-NamMinhNeural", "Aoede": "vi-VN-HoaiMyNeural"}
log = {}
for key, voice, style, text in LINES:
    dest = OUT / f"{key}.wav"
    try:
        ai.gemini_tts(None, voice, dest, expect=text, style='in Vietnamese with a Hanoi accent, ' + style)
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
