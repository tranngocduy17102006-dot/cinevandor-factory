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


def _tts_once(text, voice, dest_wav):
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


def _norm(t):
    import re, unicodedata
    return re.sub(r"[^\w ]", " ", unicodedata.normalize("NFC", t.lower())).split()


def heard_ok(wav, expect):
    """Ask Gemini to transcribe; reject takes where the style instruction was read aloud or words are missing."""
    import difflib
    b64 = base64.b64encode(open(wav, "rb").read()).decode()
    heard = gemini([{"inlineData": {"mimeType": "audio/wav", "data": b64}},
                    {"text": "Transcribe exactly what is spoken, word for word, in the original language. Output only the transcript."}],
                   listen=True, temperature=0)
    a, b = _norm(heard), _norm(expect)
    ratio = difflib.SequenceMatcher(None, a, b).ratio()
    import subprocess
    secs = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(wav)],
                                capture_output=True, text=True).stdout or 0)
    # listeners sometimes skip a leaked English instruction, so also reject takes far longer than the line needs
    too_long = secs > len(b) / 2.2 + 2.0
    return ratio >= 0.7 and len(a) <= len(b) * 1.4 + 2 and not too_long, heard, ratio


def gemini_tts(text, voice, dest_wav, expect=None, style=None):
    """Emotional speech. Pass the spoken line as `expect` (and the delivery as `style`) so takes that read the
    instruction aloud are caught by a Gemini listener and redone; the last resort speaks the plain line."""
    if expect is None:
        return _tts_once(text, voice, dest_wav)
    prompts = [text] if style is None else [f"{style}: {expect}", f"Say {style}: {expect}"]
    prompts.append(expect)
    last = None
    for p in prompts:
        _tts_once(p, voice, dest_wav)
        try:
            ok, heard, ratio = heard_ok(dest_wav, expect)
        except Exception as e:  # listener down: trust the take
            print("tts check skipped:", e)
            return dest_wav
        print(f"tts check {ratio:.2f} heard={heard[:80]!r}")
        if ok:
            return dest_wav
        last = heard
    print("tts: all takes off-script, kept plain read; last heard:", last)
    return dest_wav


def _live_models(url, key, want, free_only=False):
    """Pick models that exist today (names change often), best first."""
    try:
        ids = [m["id"] for m in requests.get(url, headers={"Authorization": f"Bearer {key}"}, timeout=30).json().get("data", [])]
    except Exception:
        return []
    if free_only:
        ids = [i for i in ids if i.endswith(":free")]
    return sorted([i for i in ids if any(w in i.lower() for w in want)],
                  key=lambda i: min((n for n, w in enumerate(want) if w in i.lower()), default=99))


def groq(prompt, model=None, temperature=0.9):
    key = os.environ["GROQ_API_KEY"]
    models = [model] if model else _live_models("https://api.groq.com/openai/v1/models", key,
                                                ["kimi", "qwen", "llama-4", "llama-3.3", "gpt-oss", "llama"])[:4]
    err = None
    for m in models:
        r = requests.post("https://api.groq.com/openai/v1/chat/completions", headers={"Authorization": f"Bearer {key}"},
                          json={"model": m, "messages": [{"role": "user", "content": prompt}], "temperature": temperature},
                          timeout=120)
        if r.ok:
            return r.json()["choices"][0]["message"]["content"]
        err = f"{m}: {r.status_code} {r.text[:150]}"
    raise RuntimeError(f"Groq failed: {err}")


def has_openrouter():
    return bool(os.environ.get("OPENROUTER_API_KEY"))


def openrouter(prompt, models=None, temperature=0.8):
    """Chinese-language specialists (DeepSeek, Qwen, Kimi, GLM) through OpenRouter's free models available today."""
    models = models or _live_models("https://openrouter.ai/api/v1/models", os.environ["OPENROUTER_API_KEY"],
                                    ["deepseek", "qwen", "kimi", "glm"], free_only=True)[:4]
    err = "no free Chinese model listed"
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
