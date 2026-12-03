"""Lab test 8: brainstorm original video ideas with Gemini, DeepSeek/Qwen (OpenRouter) and Groq."""
import json, os, pathlib, sys
sys.path.insert(0, "scripts")
from team import ai
OUT = pathlib.Path("lab/out"); OUT.mkdir(parents=True, exist_ok=True)
brief = """You are a YouTube creative director. The creator runs two anime-style channels: CineVandor (English, US viewers)
and Mr.sacred beast (Vietnamese, Northern accent, Vietnamese viewers). He dubs partner donghua (Chinese AI anime: cultivation/xianxia,
reincarnation, system/isekai, revenge, comedy) and now wants ORIGINAL videos of his own with ORIGINAL characters (no existing anime IP).
Production: AI images (Gemini) + AI video clips of 8-10 s each (Google Omni/Veo, Kling free tier) + AI voices, made only on an iPhone, free.
So ideas must work with few clips: Shorts of 30-60 s (4-8 clips) first, and long videos as motion-comic style (still images with
subtle motion, voice acting, music). Give 10 ideas. For each: title (EN + VI), format (Short series / long motion comic), one-line hook,
why it will spread (emotion/curiosity/comedy), first episode beat sheet in 5 short beats, a recurring original mascot/narrator idea if any,
and how many 8-second clips it needs. Prefer ideas that can become a series with recurring characters. Return JSON list."""
res = {}
for name, fn in (("gemini", lambda: ai.gemini([{"text": brief}], as_json=True, temperature=1.0)),
                 ("deepseek_qwen", lambda: ai.openrouter(brief + "\nReturn only JSON.", temperature=1.0)),
                 ("groq", lambda: ai.groq(brief + "\nReturn only JSON.", temperature=1.0))):
    try:
        res[name] = fn()
    except Exception as e:
        res[name] = f"ERROR {e}"[:400]
json.dump(res, open(OUT / "ideas.json", "w"), ensure_ascii=False, indent=1)
print({k: (len(v) if isinstance(v, (list, str)) else v) for k, v in res.items()})
