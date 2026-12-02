"""Script writer (Gemini, Groq optional): localized, funny lines that fit each line's speaking time."""
import json, pathlib
from . import ai

BUDGET = {"en": 15, "vi": 13}  # characters per second of original speech


def lessons(limit=15):
    tips = []
    for f in sorted(pathlib.Path("out").glob("*/review_*.json"))[-6:]:
        try:
            tips += json.loads(f.read_text()).get("top_fixes", [])
        except Exception:
            pass
    return tips[-limit:]


def write(lines, notes, speakers_of, speakers):
    style = pathlib.Path("docs/translation_style.md").read_text()
    learned = "\n".join(f"- {t}" for t in lessons()) or "- (none yet)"
    rows = []
    for i, l in enumerate(lines):
        w = max(l.get("zh_end", l["start"] + 1.5) - l["start"], 0.4) + 0.3
        n = notes.get(i, {})
        g = (speakers.get(speakers_of.get(i), {}) or {}).get("gender", n.get("gender", "?"))
        rows.append(f"{i}|spk{speakers_of.get(i, '?')}({g})|{n.get('emotion', '?')}|max_en={int(BUDGET['en'] * w)}|"
                    f"max_vi={int(BUDGET['vi'] * w)}|src={l.get('zh') or ''}|draft_en={l.get('en', '')}|draft_vi={l.get('vi', '')}")
    out = {}
    for k in range(0, len(rows), 60):
        chunk = rows[k:k + 60]
        prompt = (style + "\n\nLessons from previous audience reviews (apply them):\n" + learned +
                  "\n\nRewrite every line below for the dub. Keep meaning and plot facts, make it natural and fun, "
                  "respect max_en/max_vi character limits strictly, match the speaker's gender in Vietnamese pronouns, "
                  "vary repeated ideas. Return JSON list of {\"i\":int,\"en\":str,\"vi\":str}.\n"
                  "Columns: index|speaker(gender)|emotion|max_en|max_vi|source|draft_en|draft_vi\n" + "\n".join(chunk))
        if any(l.get("zh") for l in lines) and ai.has_openrouter():  # Chinese specialist explains jokes/puns first
            try:
                notes_zh = ai.openrouter("Explain briefly in English the meaning, tone, slang, puns or jokes of each Chinese "
                                         "anime line below (keep the index). Lines:\n" + "\n".join(r.split("|draft_en=")[0] for r in chunk))
                prompt += "\n\nNotes from a native Chinese expert about the source lines:\n" + notes_zh[:6000]
            except Exception as e:
                print("WARNING chinese expert skipped:", e, flush=True)
        try:
            for x in ai.text_json(prompt, temperature=0.8):
                out[int(x["i"])] = x
        except Exception as e:
            print("WARNING writer chunk skipped:", e, flush=True)
    return out
