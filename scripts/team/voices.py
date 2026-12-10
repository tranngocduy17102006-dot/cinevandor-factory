"""Voice actors: VieNeu-TTS (Vietnamese clone), Chatterbox (English clone with emotion), Gemini TTS for peaks."""
from . import ai

_M = {}
PEAK = {"shout", "angry", "afraid", "crying", "sad", "surprised"}
GEMINI_VOICE = {("vi", "m"): "Puck", ("vi", "f"): "Kore", ("en", "m"): "Fenrir", ("en", "f"): "Aoede"}
STYLE_VI = {"shout": "gào lên", "angry": "giận dữ", "afraid": "hoảng sợ, run rẩy", "crying": "nghẹn ngào sắp khóc",
            "sad": "buồn bã", "surprised": "sửng sốt"}


def vieneu(text, ref, dest):
    if "vi" not in _M:
        from vieneu import Vieneu
        _M["vi"] = Vieneu()
    a = _M["vi"].infer(text, ref_audio=str(ref), denoise=True)
    _M["vi"].save(a, str(dest))
    return dest


# VieNeu v3 Turbo understands a few non-verbal tags written straight into the text (experimental upstream feature)
NONVERBAL = {"smug": "[cười]", "sarcastic": "[cười]", "happy": "[cười]", "sad": "[thở dài]"}


def nonverbal_tag(note, text, min_intensity=0.6):
    """Tag to put in front of a Vietnamese line so VieNeu laughs/sighs before it, or None."""
    emo = (note or {}).get("emotion")
    tag = NONVERBAL.get(emo)
    if not tag or "[" in text:
        return None
    try:
        inten = float((note or {}).get("intensity", 0.5) or 0.5)
    except Exception:
        inten = 0.5
    need = min_intensity if tag == "[cười]" else min_intensity - 0.2  # sighs fit sad lines more often than laughs fit happy ones
    return tag if inten >= need else None


def chatterbox(text, ref, dest, intensity):
    import torchaudio
    if "en" not in _M:
        from chatterbox.tts import ChatterboxTTS
        _M["en"] = ChatterboxTTS.from_pretrained(device="cpu")
    w = _M["en"].generate(text, audio_prompt_path=str(ref), exaggeration=0.35 + 0.55 * intensity,
                          cfg_weight=max(0.5 - 0.25 * intensity, 0.25))
    torchaudio.save(str(dest), w, _M["en"].sr)
    return dest


def peak(lang, text, note, gender, dest):
    emo = note.get("emotion", "shout")
    if lang == "vi":
        style = f"in Vietnamese with a Hanoi accent, as a young {'woman' if gender == 'f' else 'man'}, {emo}"
    else:
        style = f"as a young {'woman' if gender == 'f' else 'man'}, {emo}, {note.get('delivery', '')}".rstrip(", ")
    return ai.gemini_tts(None, GEMINI_VOICE[(lang, gender)], dest, expect=text, style=style)


# --- Gemini cast: every line spoken by a native-sounding Gemini voice, one distinct voice per character ---
POOL = {"m": {"young": ["Puck", "Fenrir", "Iapetus", "Enceladus", "Achird"], "old": ["Gacrux", "Algenib", "Charon", "Orus"]},
        "f": {"young": ["Leda", "Zephyr", "Kore", "Despina"], "old": ["Sulafat", "Aoede", "Vindemiatrix"]}}
EMO_VI = {"shout": "hét lớn", "angry": "giận dữ", "afraid": "sợ hãi run rẩy", "crying": "nghẹn ngào", "sad": "buồn bã",
          "surprised": "sửng sốt", "happy": "vui vẻ", "excited": "hào hứng", "calm": "bình thản", "smug": "tự mãn",
          "sarcastic": "mỉa mai", "whisper": "thì thầm", "neutral": "tự nhiên"}


def cast(speaker_info):
    """speaker_info: {cluster: {"gender": "m"/"f", "age": "old"/"young"}} in order of first line -> {cluster: voice}."""
    used, out = set(), {}
    for c, info in speaker_info.items():
        g = info.get("gender", "m") if info.get("gender") in ("m", "f") else "m"
        age = "old" if str(info.get("age", "")).lower() in ("old", "elderly", "senior", "middle", "middle-aged") else "young"
        pool = POOL[g][age] + POOL[g]["young" if age == "old" else "old"]
        v = next((x for x in pool if x not in used), pool[0])
        used.add(v); out[c] = v
    return out


def gemini_line(text, voice, note, gender, age, dest, budget_s=None):
    emo = note.get("emotion", "neutral") or "neutral"
    who = ("an old " if age == "old" else "a young ") + ("woman" if gender == "f" else "man")
    pace = ", speaking briskly" if budget_s and len(text) / max(budget_s, 0.3) > 13 else ""
    style = (f"in natural Vietnamese with a Hanoi (Northern) accent, as {who}, {EMO_VI.get(emo, emo)}"
             f"{', ' + note['delivery'] if note.get('delivery') else ''}{pace}")
    return ai.gemini_tts(None, voice, dest, expect=text, style=style)


def vieneu_preset(text, voice_name, dest, temperature=0.9):
    """Native Vietnamese preset voice (no cloning), e.g. 'Adam bựa', 'Trúc Ly'."""
    if "vi" not in _M:
        from vieneu import Vieneu
        _M["vi"] = Vieneu()
    m = _M["vi"]
    audio = m.infer(text, voice=voice_name, temperature=temperature)
    m.save(audio, str(dest))
    return dest
