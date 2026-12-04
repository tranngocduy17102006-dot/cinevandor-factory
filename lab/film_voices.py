"""Record every line of film/lodan1/script.json with Gemini TTS (checked for leaked instructions). Resumable."""
import json, sys, os, subprocess
sys.path.insert(0, "scripts/team"); import ai
S = json.load(open("film/lodan1/script.json")); OUT = "film/lodan1/voice"; os.makedirs(OUT, exist_ok=True)
log = {}
for i, (scene, who, text, emo) in enumerate(S["lines"]):
    dest = f"{OUT}/v{i:02d}.wav"
    if os.path.exists(dest): continue
    main, backup, persona = S["voices"][who]
    style = f"in Vietnamese with a Hanoi accent, as {persona}, {emo}"
    err = ""
    for v in (main, backup):
        try:
            ai.gemini_tts(None, v, dest, expect=text, style=style); log[i] = v; break
        except Exception as e:
            err = str(e); print(i, v, "failed:", err[:200]); log[i] = "fail"
            if "429" in err or "quota" in err.lower(): break
    if log.get(i) == "fail" and ("429" in err or "quota" in err.lower()):
        print("quota reached, stopping; rerun later resumes"); break
    print(i, log.get(i))
json.dump(log, open(f"{OUT}/log_{len(os.listdir(OUT))}.json", "w"))
