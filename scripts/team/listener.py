"""Emotion coach (Gemini listens to the original voices): emotion, intensity, gender and age for every line."""
import subprocess
from . import ai

EMOTIONS = "calm, happy, playful, angry, shout, sad, crying, afraid, surprised, whisper, serious, smug"


def listen(vocals, lines, work):
    clip = f"{work}/vocals_listen.mp3"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(vocals), "-ac", "1", "-ar", "16000", "-b:a", "32k", clip], check=True)
    table = "\n".join(f"{i}|{l['start']:.2f}-{l.get('zh_end', l['start'] + 1.5):.2f}|{l.get('zh') or l.get('en', '')}"
                      for i, l in enumerate(lines))
    prompt = ("You are a dubbing director. The audio is the isolated original voice track of an anime episode. "
              "For EVERY numbered line below (index|start-end seconds|text), listen to that time window and return a JSON list "
              "of objects {\"i\":int, \"emotion\":one of [" + EMOTIONS + "], \"intensity\":0..1, "
              "\"gender\":\"m\"|\"f\", \"age\":\"child\"|\"teen\"|\"adult\"|\"elder\", \"delivery\":short English acting note}. "
              "Judge by the sound, not only the words.\n" + table)
    try:
        got = ai.gemini([ai.audio_part(clip), {"text": prompt}], listen=True, as_json=True, temperature=0.2)
        return {int(x["i"]): x for x in got if "i" in x}
    except Exception as e:
        print("WARNING listener skipped:", e, flush=True)
        return {}
