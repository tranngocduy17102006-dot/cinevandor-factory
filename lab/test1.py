"""Lab test: free emotional/cloned voices, speaker clustering, and free LLMs via GitHub Models."""
import json, os, subprocess, pathlib, time, traceback
import numpy as np
OUT = pathlib.Path("lab/out"); OUT.mkdir(parents=True, exist_ok=True)
W = pathlib.Path("/tmp/lab"); W.mkdir(exist_ok=True)
log = {}
def run(c): subprocess.run(c, check=True)
def step(name):
    def deco(f):
        t = time.time()
        try:
            log[name] = {"ok": True, "result": f()}
        except Exception as e:
            log[name] = {"ok": False, "error": repr(e), "trace": traceback.format_exc()[-1500:]}
        log[name]["seconds"] = round(time.time() - t, 1)
        json.dump(log, open(OUT / "log.json", "w"), ensure_ascii=False, indent=1)
    return deco

job = json.load(open("jobs/ds1p1/job.json"))
L = job["lines"][:20]

# 1) free LLMs through GitHub Models (uses the workflow's GITHUB_TOKEN)
@step("github_models")
def _():
    import requests
    h = {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Content-Type": "application/json"}
    cat = requests.get("https://models.github.ai/catalog/models", headers=h, timeout=60)
    models = [m.get("id") for m in cat.json()] if cat.ok else cat.text[:300]
    style = open("docs/translation_style.md").read()
    src = "\n".join(f"{i}|{l['en']}" for i, l in enumerate(L[:10]))
    res = {}
    for m in ["openai/gpt-4.1-mini", "openai/gpt-4o-mini", "deepseek/DeepSeek-V3-0324", "meta/Llama-3.3-70B-Instruct"]:
        body = {"model": m, "messages": [
            {"role": "system", "content": style},
            {"role": "user", "content": "Localize these anime dub lines into natural, funny Northern Vietnamese. Return JSON list of {i, vi, emotion} where emotion is one of calm,happy,angry,sad,afraid,surprised,shout,whisper.\n" + src}],
            "temperature": 0.8}
        r = requests.post("https://models.github.ai/inference/chat/completions", headers=h, json=body, timeout=120)
        res[m] = r.json()["choices"][0]["message"]["content"] if r.ok else f"{r.status_code} {r.text[:300]}"
    return {"catalog": models, "answers": res}

# 2) separate voices for the first 60 s
@step("demucs")
def _():
    run(["ffmpeg", "-y", "-v", "error", "-i", "jobs/ds1p1/video.mp4", "-t", "60", "-vn", "-ac", "2", "-ar", "44100", str(W / "a.wav")])
    run(["python", "-m", "demucs", "--two-stems", "vocals", "-n", "htdemucs", "-o", str(W), str(W / "a.wav")])
    return "ok"
voc = W / "htdemucs" / "a" / "vocals.wav"

def clip(i, dst, pad=0.1):
    l = L[i]
    run(["ffmpeg", "-y", "-v", "error", "-ss", str(max(0, l["start"] - pad)), "-to", str(l["zh_end"] + pad), "-i", str(voc), "-ac", "1", "-ar", "24000", str(dst)])
    return dst

# 3) who speaks each line: ECAPA speaker embeddings + clustering
@step("speakers")
def _():
    from speechbrain.inference.speaker import EncoderClassifier
    import torch, torchaudio
    enc = EncoderClassifier.from_hparams(source="speechbrain/spkrec-ecapa-voxceleb", savedir=str(W / "ecapa"))
    embs, idx = [], []
    for i in range(len(L)):
        if L[i]["start"] > 58: continue
        f = clip(i, W / f"l{i}.wav")
        wav, sr = torchaudio.load(str(f)); wav = torchaudio.functional.resample(wav, sr, 16000)
        if wav.shape[1] < 8000: continue
        e = enc.encode_batch(wav).squeeze().numpy(); embs.append(e / np.linalg.norm(e)); idx.append(i)
    E = np.stack(embs)
    from sklearn.cluster import AgglomerativeClustering
    out = {}
    for th in (0.6, 0.7, 0.8):
        lab = AgglomerativeClustering(n_clusters=None, distance_threshold=th, metric="cosine", linkage="average").fit_predict(E)
        out[str(th)] = {str(i): int(c) for i, c in zip(idx, lab)}
    return {"labels": out, "gender_truth_f": [0, 1, 2, 3, 6, 7, 11, 12, 13, 14, 15]}

# 4) Vietnamese cloned voice (VieNeu v3 Turbo, Apache-2.0) from the original line voice
@step("vieneu")
def _():
    from vieneu import Vieneu
    tts = Vieneu()
    done = []
    for i in (0, 4, 6, 10, 16, 19):
        ref = clip(i, W / f"ref{i}.wav", 0.05)
        a = tts.infer(L[i]["vi"], ref_audio=str(ref), denoise=True)
        tts.save(a, str(OUT / f"vieneu_{i}.wav")); done.append(i)
    a = tts.infer("Hết tuyến rồi, tự đi tiếp nhé!")
    tts.save(a, str(OUT / "vieneu_default.wav"))
    return done

# 5) English emotional clone (Chatterbox) with stronger emotion
@step("chatterbox_en")
def _():
    from chatterbox.tts import ChatterboxTTS
    import torchaudio
    m = ChatterboxTTS.from_pretrained(device="cpu")
    for i, ex in ((6, 0.5), (16, 0.7), (19, 0.9)):
        w = m.generate(L[i]["en"], audio_prompt_path=str(clip(i, W / f"r{i}.wav", 0.05)), exaggeration=ex, cfg_weight=0.4)
        torchaudio.save(str(OUT / f"cb_{i}_ex{ex}.wav"), w, m.sr)
    return "ok"

for f in OUT.glob("*.wav"):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(f), "-b:a", "96k", str(f.with_suffix(".mp3"))]); f.unlink()
print(json.dumps(log, ensure_ascii=False)[:3000])
