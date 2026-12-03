"""Lab test 6: what is in the new clip (speech? language? music?), heard by Gemini."""
import json, pathlib, subprocess, sys
sys.path.insert(0, "scripts")
from team import ai
OUT = pathlib.Path("lab/out"); OUT.mkdir(parents=True, exist_ok=True)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "lab/in/v4.mp4", "-vn", "-ac", "1", "-b:a", "96k", "/tmp/v4.mp3"], check=True)
prompt = ("Listen carefully to this 8.6-second audio from a short anime-style video (characters Akaza and Doma from "
          "Demon Slayer, cosplay-like AI video). Return JSON {\"has_speech\":bool, \"language\":str, "
          "\"transcript\":[{\"start\":s,\"end\":s,\"speaker\":\"male/female\",\"text\":original,\"en\":English,\"vi\":Vietnamese}], "
          "\"music\":description, \"sound_effects\":[...], \"mood\":str}.")
try:
    res = ai.gemini([ai.audio_part("/tmp/v4.mp3"), {"text": prompt}], listen=True, as_json=True, temperature=0.1)
except Exception as e:
    res = {"error": str(e)}
json.dump(res, open(OUT / "v4.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False)[:2000])
