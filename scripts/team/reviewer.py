"""Audience panel (Gemini listens to the finished dub): viewers of many ages score it and list fixes."""
import json, subprocess
from . import ai

PANEL = [
    "13-year-old boy, anime fan, watches on phone", "16-year-old girl, loves romance and cute characters",
    "19-year-old university student, harsh critic of AI dubs", "24-year-old gamer, likes jokes and memes",
    "28-year-old office worker watching at lunch", "33-year-old mother half-listening while cooking",
    "40-year-old man who rarely watches anime", "55-year-old grandfather, slow listener",
    "professional dubbing director", "professional sound engineer", "YouTube retention analyst",
    "native speaker who checks grammar and pronunciation",
]


def _one(clip, prompt):
    res = {"error": "panel not run"}
    for temp in (0.6, 0.3):  # broken JSON happens now and then: ask once more, a little calmer
        try:
            res = ai.gemini([ai.audio_part(clip), {"text": prompt}], listen=True, as_json=True, temperature=temp)
            break
        except Exception as e:
            res = {"error": str(e)}
            print("panel attempt failed:", str(e)[:200])
    if isinstance(res, list):  # Gemini sometimes wraps the answer in a list
        res = next((r for r in res if isinstance(r, dict)), {"error": "panel answer was not an object"})
    return res


def _facts_text(facts):
    sc = (facts or {}).get("speech_clarity") or {}
    if not isinstance(sc, dict) or sc.get("median_db") is None:
        return ""
    return (f"\nMeasured facts (trust these over guesses): in the 300-4000 Hz speech band the dubbed voice is a median "
            f"{sc.get('median_db')} dB louder than the background (worst 10% of lines: {sc.get('worst10_db')} dB). "
            "Only complain that music drowns the voice if you can name a timestamp where it actually happens.\n")


def review(final_mp4, lang, dest_json, passes=1, facts=None):
    clip = str(dest_json).replace(".json", ".mp3")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(final_mp4), "-vn", "-ac", "1", "-ar", "22050", "-b:a", "48k", clip], check=True)
    language = "Vietnamese (Northern accent)" if lang == "vi" else "American English"
    prompt = (f"This is a fan-dub of an anime episode in {language} for YouTube. Listen to all of it. "
              "Role-play each viewer below independently, from easy-going to very harsh. For each give scores 0-10 for "
              "emotion, voice_match (right gender/age/character), lip_timing_feel, script_fun_natural, audio_mix, overall, "
              "plus up to 3 issues with mm:ss timestamps. Then give top_fixes: the 8 most important concrete changes for the "
              "NEXT episode, written as short instructions. Return JSON {\"viewers\":[{\"who\":str,\"scores\":{...},"
              "\"issues\":[str]}],\"averages\":{...},\"top_fixes\":[str]}. Write issues/top_fixes in Vietnamese.\n"
              "Viewers:\n" + "\n".join(f"- {p}" for p in PANEL))
    prompt += _facts_text(facts)
    runs = [_one(clip, prompt) for _ in range(max(1, min(int(passes), 3)))]
    good = [r for r in runs if isinstance(r.get("averages"), dict)]
    res = good[0] if good else runs[0]
    if len(good) > 1:  # several independent panels: average the scores, merge the fixes (less noise)
        keys = set().union(*(g["averages"].keys() for g in good))
        avg = {}
        for k in keys:
            vals = [float(g["averages"][k]) for g in good if isinstance(g["averages"].get(k), (int, float))]
            if vals:
                avg[k] = round(sum(vals) / len(vals), 2)
        fixes, seen = [], set()
        for row in zip(*[g.get("top_fixes") or [] for g in good]):
            for f in row:
                if isinstance(f, str) and f.strip().lower() not in seen:
                    seen.add(f.strip().lower()); fixes.append(f)
        res = dict(res, averages=avg, top_fixes=fixes[:8], passes=len(good),
                   averages_by_pass=[g["averages"] for g in good])
    with open(dest_json, "w") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return res
