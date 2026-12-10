"""Lab 11/12: do VieNeu v3 Turbo non-verbal tags ([cười], [thở dài]) work, or are they read aloud as words?"""
import json, pathlib, subprocess, sys, importlib, inspect, os
out = pathlib.Path("lab/out/vieneu_tags"); out.mkdir(parents=True, exist_ok=True)
res = {}
import vieneu
from vieneu import Vieneu
res["vieneu_version"] = getattr(vieneu, "__version__", "?")
# does the package mention tags / normalisation?
root = pathlib.Path(vieneu.__file__).parent
hits = []
for p in root.rglob("*.py"):
    t = p.read_text(errors="ignore")
    for kw in ("[cười]", "thở dài", "nonverbal", "normaliz", "sea_g2p", "sea-g2p"):
        if kw in t:
            hits.append(f"{p.relative_to(root)}:{kw}")
res["package_hits"] = sorted(set(hits))[:60]
m = Vieneu()
try:
    res["voices"] = [v if isinstance(v, str) else str(v) for v in (m.list_preset_voices() if hasattr(m, "list_preset_voices") else [])][:40]
except Exception as e:
    res["voices"] = str(e)
S = {
    "plain_laugh": "Ha, ngươi tưởng ta sợ sao? Đúng là nực cười.",
    "tag_laugh": "[cười] Ha, ngươi tưởng ta sợ sao? Đúng là nực cười.",
    "plain_sigh": "Thôi được rồi, ta sẽ đi cùng ngươi.",
    "tag_sigh": "[thở dài] Thôi được rồi, ta sẽ đi cùng ngươi.",
    "tag_mid": "Ngươi nói thật à? [cười] Vậy thì ta chờ xem.",
    "numbers": "Năm 2026, hắn đã luyện 99% công lực, cách đây 3 ngày.",
}
from faster_whisper import WhisperModel
asr = WhisperModel("small", device="cpu", compute_type="int8")
for k, text in S.items():
    for voice in (None,):
        dest = out / f"{k}.wav"
        try:
            a = m.infer(text)
            m.save(a, str(dest))
            dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(dest)],
                                       capture_output=True, text=True).stdout.strip() or 0)
            segs, _ = asr.transcribe(str(dest), language="vi", beam_size=5)
            tr = " ".join(s.text.strip() for s in segs)
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(dest), "-b:a", "96k", str(dest.with_suffix(".mp3"))])
            dest.unlink()
            res[k] = {"text": text, "dur": round(dur, 2), "asr": tr,
                      "tag_read_aloud": ("cười" in tr.lower().replace("nực cười", "")) if "cười]" in text else ("thở dài" in tr.lower() if "thở dài]" in text else None)}
        except Exception as e:
            res[k] = {"error": str(e)[:300]}
        print(k, res[k], flush=True)
(out / "result.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(res, ensure_ascii=False, indent=1))
