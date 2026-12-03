"""Check why l0/l1 are long; make plain-read alternates and transcribe all with timestamps."""
import json, sys, base64
sys.path.insert(0, "scripts/team"); import ai
D = "lab/out/micro/"
ai._tts_once("Cả tông môn luyện đan ba năm. Còn tao à? Ba phút.", "Puck", D + "l0b.wav")
ai._tts_once("Đan dược phải luyện bốn mươi chín ngày! Kẻ nào nóng vội... sẽ nổ tan xác!", "Fenrir", D + "l1b.wav")
ai._tts_once("Say smugly, fast and cocky: Cả tông môn luyện đan ba năm. Còn tao à? Ba phút.", "Puck", D + "l0c.wav")
ai._tts_once("Shout angrily like a stern old master: Đan dược phải luyện bốn mươi chín ngày! Kẻ nào nóng vội... sẽ nổ tan xác!", "Fenrir", D + "l1c.wav")
res = {}
for k in ["l0", "l1", "l0b", "l1b", "l0c", "l1c"]:
    b64 = base64.b64encode(open(D + k + ".wav", "rb").read()).decode()
    res[k] = ai.gemini([{"inlineData": {"mimeType": "audio/wav", "data": b64}},
                        {"text": "Transcribe every spoken word (any language) with start-end seconds per phrase, e.g. [0.0-1.2] text. Also note long pauses and rate the emotion 1-10."}],
                       listen=True, temperature=0)
    print(k, res[k])
json.dump(res, open(D + "check.json", "w"), ensure_ascii=False, indent=1)
