"""Lab 12/12: A/B on the REAL sq2 episode (read only). Same Vietnamese voice track, two mixes:
A = today's voice-over mix (original soundtrack ducked as one piece)
B = stem_duck (BS-RoFormer splits the original: music/SFX ducked gently, Chinese voices ducked ~20 dB while the dub speaks)
Measures speech clarity and lets the audience panel (2 passes each) score both."""
import json, pathlib, subprocess, sys, re
sys.path.insert(0, "scripts")
import dub
from team import separator, reviewer
out = pathlib.Path("lab/out/stem_duck"); out.mkdir(parents=True, exist_ok=True)
work = pathlib.Path("work/stem_ab"); work.mkdir(parents=True, exist_ok=True)
res = {}
def run(c): subprocess.run([str(x) for x in c], check=True)
job = json.loads(pathlib.Path("jobs/sq2/job.json").read_text())
dur = float(job["duration"])
run(["ffmpeg", "-y", "-v", "error", "-i", "jobs/sq2/video.mp4", "-vn", "-ac", "2", "-ar", "44100", work / "orig.wav"])
run(["ffmpeg", "-y", "-v", "error", "-i", "out/sq2/sq2_vi_voice.flac", "-ac", "2", "-ar", "44100", work / "voice.wav"])
inst, voc, tool = separator.separate(work / "orig.wav", work)
res["separator"] = tool
def ts(t):
    h, m, s = t.replace(",", ".").split(":"); return int(h) * 3600 + int(m) * 60 + float(s)
timeline = []
for blk in pathlib.Path("out/sq2/sq2_vi.srt").read_text().split("\n\n"):
    m = re.search(r"(\d+:\d+:\d+,\d+) --> (\d+:\d+:\d+,\d+)", blk)
    if m:
        timeline.append((ts(m.group(1)), ts(m.group(2)), ""))
res["lines"] = len(timeline)
A_in = ["-i", work / "orig.wav", "-i", work / "voice.wav"]
A = ["[0:a]volume=0.85[bg]", "[1:a]apad[vm]", "[vm]asplit=2[vk][vo]",
     "[bg][vk]sidechaincompress=threshold=0.03:ratio=5:attack=15:release=350:makeup=1[bgd]",
     "[bgd][vo]amix=inputs=2:normalize=0:duration=first,loudnorm=I=-14:TP=-1.5:LRA=11[a]"]
B_in = ["-i", inst, "-i", work / "voice.wav", "-i", voc]
B = ["[0:a]volume=0.85[bg]", "[1:a]apad[vm]", "[vm]asplit=3[vk1][vk2][vo]", "[2:a]volume=0.9[ov]",
     "[ov][vk1]sidechaincompress=threshold=0.004:ratio=20:attack=5:release=300:makeup=1[ovd]",
     "[bg][vk2]sidechaincompress=threshold=0.03:ratio=4:attack=15:release=350:makeup=1[bgi]",
     "[bgi][ovd]amix=inputs=2:normalize=0[bgd]",
     "[bgd][vo]amix=inputs=2:normalize=0:duration=first,loudnorm=I=-14:TP=-1.5:LRA=11[a]"]
for name, inp, f in (("A_classic", A_in, A), ("B_stem_duck", B_in, B)):
    r = {}
    mix = work / f"{name}.wav"
    run(["ffmpeg", "-y", "-v", "error", *inp, "-filter_complex", ";".join(f), "-map", "[a]", "-t", f"{dur:.2f}", mix])
    r["speech_clarity"] = dub.speech_clarity([str(x) for x in inp], f, timeline, work / f"cl_{name}", dur)
    run(["ffmpeg", "-y", "-v", "error", "-ss", "0", "-t", "45", "-i", mix, "-c:a", "libmp3lame", "-b:a", "128k", out / f"{name}_45s.mp3"])
    try:
        rv = reviewer.review(mix, "vi", work / f"review_{name}.json", passes=2)
        r["panel"] = rv.get("averages") or rv.get("error")
        r["top_fixes"] = (rv.get("top_fixes") or [])[:6]
    except Exception as e:
        r["panel"] = f"error: {e}"
    res[name] = r
    (out / "result.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
print(json.dumps(res, ensure_ascii=False, indent=1))
