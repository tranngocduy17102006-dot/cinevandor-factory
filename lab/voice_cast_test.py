"""Quick check of the Gemini cast voices on a few lines from sd2."""
import sys, json, os
sys.path.insert(0, "scripts"); sys.path.insert(0, "scripts/team")
from team import voices as tv
os.makedirs("lab/out/cast", exist_ok=True)
cast = tv.cast({0: {"gender": "m", "age": "young"}, 1: {"gender": "m", "age": "old"}, 2: {"gender": "f", "age": "young"}})
print("cast", cast)
tests = [(0, "Thống tử ơi, cuối cùng mày cũng tới!", {"emotion": "excited"}, "m", "young", 1.8),
         (1, "Đồ nhi, vi sư sắp tọa hóa rồi.", {"emotion": "sad", "delivery": "weak, dying"}, "m", "old", 2.2),
         (2, "Chúc mừng ký chủ nhận được Ngũ Lôi Chính Pháp.", {"emotion": "neutral", "delivery": "robotic system announcer"}, "f", "young", 2.6),
         (0, "Tao là bố mày!", {"emotion": "shout"}, "m", "young", 1.0)]
res = {}
for k, (c, t, n, g, a, w) in enumerate(tests):
    d = f"lab/out/cast/t{k}.wav"
    try:
        tv.gemini_line(t, cast[c], n, g, a, d, w); res[k] = "ok"
    except Exception as e:
        res[k] = repr(e)[:300]
    print(k, res[k])
json.dump(res, open("lab/out/cast/res.json", "w"), ensure_ascii=False)
