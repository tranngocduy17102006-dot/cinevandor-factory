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
