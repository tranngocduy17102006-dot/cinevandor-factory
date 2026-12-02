"""Calls to outside AIs. Keys come from GitHub Actions secrets; nothing is printed or stored."""
import base64, json, os, time
import requests

GEMINI = "https://generativelanguage.googleapis.com/v1beta"
TEXT_MODELS = ["models/gemini-3.5-flash", "models/gemini-3.5-flash-lite", "models/gemini-flash-lite-latest"]
LISTEN_MODELS = ["models/gemini-3.5-flash-lite", "models/gemini-3.5-flash", "models/gemini-flash-lite-latest"]
TTS_MODELS = ["models/gemini-3.8-flash-tts", "models/gemini-3.1-flash-tts-preview", "models/gemini-2.5-flash-preview-tts"]
_avail = {}


def has_gemini():
    return bool(os.environ.get("GEMINI_API_KEY"))


def has_groq():
    return bool(os.environ.get("GROQ_API_KEY"))


def _h():
    return {"x-goog-api-key": os.environ["GEMINI_API_KEY"], "Content-Type": "application/json"}


def _models():
    if "list" not in _avail:
        r = requests.get(f"{GEMINI}/models?pageSize=300", headers=_h(), timeout=60)
        _avail["list"] = [m["name"] for m in r.json().get("models", [])] if r.ok else []
    return _avail["list"]


def _pick(prefs):
    names = _models()
    return next((m for m in prefs if m in names), prefs[0])


def _chain(prefs):
    names = _models()
    return [m for m in prefs if m in names] or prefs[:1]


def _post(model, body, timeout=600, tries=4):
    for k in range(tries):
        try:
            r = requests.post(f"{GEMINI}/{model}:generateContent", headers=_h(), json=body, timeout=timeout)
        except requests.RequestException as e:
            err = repr(e)
        else:
            if r.ok:
                return r.json()
            err = f"{r.status_code} {r.text[:300]}"
            if r.status_code not in (429, 500, 502, 503, 504):
                break
        time.sleep(20 * (k + 1))
    raise RuntimeError(f"Gemini {model} failed: {err}")


def audio_part(path, mime="audio/mp3"):
    return {"inline_data": {"mime_type": mime, "data": base64.b64encode(open(path, "rb").read()).decode()}}


def gemini(parts, *, listen=False, as_json=False, temperature=0.7):
    cfg = {"temperature": temperature}
    if as_json:
        cfg["responseMimeType"] = "application/json"
    err = None
    for model in _chain(LISTEN_MODELS if listen else TEXT_MODELS):  # overloaded? hand the job to the next model
        try:
            out = _post(model, {"contents": [{"parts": parts}], "generationConfig": cfg}, tries=2)
            break
        except RuntimeError as e:
            err = e
    else:
        raise err
    text = "".join(p.get("text", "") for p in out["candidates"][0]["content"]["parts"])
    if as_json:
        text = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```")
        return json.loads(text)
    return text


def gemini_tts(text, voice, dest_wav):
    """Emotional speech; the style instruction is written into the text itself."""
    body = {"contents": [{"parts": [{"text": text}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
    err = None
    for model in _chain(TTS_MODELS):
        try:
            out = _post(model, body, timeout=180, tries=2)
            break
        except RuntimeError as e:
            err = e
    else:
        raise err
    pcm = base64.b64decode(out["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
    import subprocess, tempfile
    with tempfile.NamedTemporaryFile(suffix=".pcm", delete=False) as f:
        f.write(pcm)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "s16le", "-ar", "24000", "-ac", "1", "-i", f.name, str(dest_wav)], check=True)
    return dest_wav


def groq(prompt, model="llama-3.3-70b-versatile", temperature=0.9):
    r = requests.post("https://api.groq.com/openai/v1/chat/completions",
                      headers={"Authorization": f"Bearer {os.environ['GROQ_API_KEY']}"},
                      json={"model": model, "messages": [{"role": "user", "content": prompt}], "temperature": temperature},
                      timeout=120)
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]


def has_openrouter():
    return bool(os.environ.get("OPENROUTER_API_KEY"))


def openrouter(prompt, models=("deepseek/deepseek-chat-v3.1:free", "qwen/qwen3-235b-a22b:free", "deepseek/deepseek-r1:free"),
               temperature=0.8):
    """Chinese-language specialists (DeepSeek, Qwen) through OpenRouter's free models."""
    err = None
    for m in models:
        try:
            r = requests.post("https://openrouter.ai/api/v1/chat/completions",
                              headers={"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}"},
                              json={"model": m, "messages": [{"role": "user", "content": prompt}], "temperature": temperature},
                              timeout=180)
            if r.ok:
                return r.json()["choices"][0]["message"]["content"]
            err = f"{r.status_code} {r.text[:200]}"
        except requests.RequestException as e:
            err = repr(e)
    raise RuntimeError(f"OpenRouter failed: {err}")


def text_json(prompt, temperature=0.8):
    """Ask the best available writer; if one is busy, hand the job to the next AI."""
    errs = []
    if has_gemini():
        try:
            return gemini([{"text": prompt}], as_json=True, temperature=temperature)
        except Exception as e:
            errs.append(f"gemini: {e}")
    for name, ok, fn in (("openrouter", has_openrouter, openrouter), ("groq", has_groq, groq)):
        if ok():
            try:
                t = fn(prompt + "\nReturn ONLY the JSON, no other text.", temperature=temperature)
                t = t[t.find("["):t.rfind("]") + 1] if "[" in t else t
                return json.loads(t)
            except Exception as e:
                errs.append(f"{name}: {e}")
    raise RuntimeError("; ".join(errs) or "no AI key available")
