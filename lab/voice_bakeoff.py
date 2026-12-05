"""Vietnamese voice bake-off: same lines, different free engines, so the user can pick by ear."""
import subprocess, sys, os, json, inspect, traceback
O = "lab/out/bake"; os.makedirs(O, exist_ok=True)
LINES = [("young", "Thống tử ơi, cuối cùng mày cũng tới!"), ("old", "Đồ nhi, vi sư sắp tọa hóa rồi."),
         ("young", "Hôm nay không dọa lão ta tè ra quần, thì phải dọa tới mức tiêu chảy!"), ("young", "Tao là bố mày!")]
log = {}
def sh(*a): return subprocess.run(list(a), capture_output=True, text=True)
def join(parts, out):
    if not parts: return
    lst = O + "/list.txt"
    with open(lst, "w") as f:
        for p in parts: f.write(f"file '{os.path.abspath(p)}'\n")
    sh("ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-af", "apad=pad_dur=0.5,loudnorm=I=-16", "-ar", "44100", "-b:a", "128k", out)

# A) Microsoft Edge neural voices (native Vietnamese)
sh(sys.executable, "-m", "pip", "install", "-q", "edge-tts")
parts = []
for k, (age, t) in enumerate(LINES):
    v = "vi-VN-NamMinhNeural"; rate = "-8%" if age == "old" else "+5%"; pitch = "-12Hz" if age == "old" else "+0Hz"
    out = f"{O}/a{k}.mp3"; r = sh("edge-tts", "--voice", v, f"--rate={rate}", f"--pitch={pitch}", "--text", t, "--write-media", out)
    if os.path.exists(out): parts.append(out)
    else: log["edge_err"] = r.stderr[-300:]
join(parts, f"{O}/A_Edge_NamMinh.mp3")

# B) VieNeu-TTS built-in native voices
try:
    r = sh(sys.executable, "-m", "pip", "install", "-q", "vieneu")
    if r.returncode: sh(sys.executable, "-m", "pip", "install", "-q", "vieneu", "--extra-index-url", "https://pnnbao97.github.io/llama-cpp-python-v0.3.16/cpu/")
    from vieneu import Vieneu
    tts = Vieneu()
    log["vieneu_methods"] = [m for m in dir(tts) if not m.startswith("_")]
    log["vieneu_infer_sig"] = str(inspect.signature(tts.infer))
    voices = None
    for name in ("list_preset_voices", "list_voices", "get_preset_voices", "preset_voices", "voices"):
        if hasattr(tts, name):
            v = getattr(tts, name); voices = v() if callable(v) else v; log["vieneu_voices_via"] = name; break
    log["vieneu_voices"] = str(voices)[:1500]
    vlist = list(voices.keys()) if isinstance(voices, dict) else list(voices or [])
    picks = vlist[:4] or [None]
    for vi, vname in enumerate(picks):
        parts = []
        for k, (age, t) in enumerate(LINES):
            out = f"{O}/b{vi}_{k}.wav"
            try:
                kw = {}
                if vname is not None:
                    for key in ("voice", "speaker", "preset", "voice_id"):
                        if key in log["vieneu_infer_sig"]: kw[key] = vname; break
                a = tts.infer(t, **kw); tts.save(a, out); parts.append(out)
            except Exception as e:
                log[f"vieneu_{vi}_{k}"] = repr(e)[:300]
        join(parts, f"{O}/B{vi+1}_VieNeu_{str(vname).replace('/', '_')[:20]}.mp3")
except Exception:
    log["vieneu_fail"] = traceback.format_exc()[-1500:]

# C) F5-TTS Vietnamese (community fine-tune), using its own sample voice if the repo ships one
try:
    sh(sys.executable, "-m", "pip", "install", "-q", "f5-tts", "huggingface_hub")
    from huggingface_hub import list_repo_files, hf_hub_download
    repo = "hynt/F5-TTS-Vietnamese-ViVoice"
    files = list_repo_files(repo); log["f5_files"] = files[:40]
    ck = next((f for f in files if f.endswith((".pt", ".safetensors"))), None)
    vocab = next((f for f in files if f.endswith(".txt") and "vocab" in f), None)
    log["f5_pick"] = [ck, vocab]
except Exception:
    log["f5_fail"] = traceback.format_exc()[-800:]

json.dump(log, open(f"{O}/log.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps(log, ensure_ascii=False, indent=1)[:4000])
