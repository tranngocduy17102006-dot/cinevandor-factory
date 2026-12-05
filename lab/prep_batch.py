"""Batch prep for shadiao episodes: Gemini reads the burned-in Chinese subtitles (OCR) and writes funny Vietnamese lines."""
import json, os, sys, base64, io, glob, time
sys.path.insert(0, "scripts/team"); import ai
from PIL import Image, ImageDraw, ImageFont
STYLE = open("docs/translation_style.md").read()
EXAMPLES = open("lab/in/batch/examples.txt").read()
OUT = "lab/out/batch"; os.makedirs(OUT, exist_ok=True)

def montage(paths, start):
    ims = [Image.open(p).convert("RGB") for p in paths]
    w = max(i.width for i in ims); h = sum(i.height + 6 for i in ims)
    m = Image.new("RGB", (w + 90, h), "white"); d = ImageDraw.Draw(m); y = 0
    for k, im in enumerate(ims):
        m.paste(im, (90, y)); d.text((5, y + im.height // 2 - 6), f"#{start + k}", fill=(255, 0, 0)); y += im.height + 6
    b = io.BytesIO(); m.save(b, "JPEG", quality=85); return base64.b64encode(b.getvalue()).decode()

def ocr(ep):
    segs = json.load(open(f"lab/in/batch/{ep}/segs.json"))["segs"]
    crops = sorted(glob.glob(f"lab/in/batch/{ep}/crops/*.png"))
    zh = {}
    for a in range(0, len(crops), 20):
        img = montage(crops[a:a + 20], a)
        prompt = ("Each row is a strip from a Chinese cartoon showing one burned-in subtitle, labelled #N on the left. "
                  "Read the Chinese subtitle in each row exactly (ignore watermarks like 虚构情节 仅供娱乐, ignore non-subtitle art). "
                  "If a row has no readable subtitle, give an empty string. Return JSON object {\"N\": \"text\", ...} for every row.")
        for t in range(3):
            try:
                r = ai.gemini([{"inlineData": {"mimeType": "image/jpeg", "data": img}}, {"text": prompt}], as_json=True, temperature=0)
                zh.update({int(k.strip("#")): v for k, v in json.loads(r).items()}); break
            except Exception as e:
                print(ep, "ocr retry", e); time.sleep(5)
    return segs, zh

def translate(ep, segs, zh, title):
    rows = [{"i": i, "t": round(s["start"], 1), "zh": zh.get(i, "")} for i, s in enumerate(segs) if zh.get(i, "").strip()]
    prompt = f"""You localize a Chinese 沙雕 (shadiao) cultivation comedy cartoon into Vietnamese for a dub on the YouTube channel "Sa Điêu Studio".
Episode title: {title}
Rules:
{STYLE}
Extra rules for this channel:
- Northern Vietnamese, funny, cheeky, natural spoken style like popular Vietnamese comedy dubs; never stiff or literal.
- Keep each line short enough to be spoken in the original subtitle's time (about 13 Vietnamese characters per second).
- Consecutive subtitle rows are often one sentence split in two: translate each row as its own piece so they still read naturally in order.
- Keep names consistent across the episode (give Chinese names a Hán-Việt reading).
- Also tag the speaker of each line with a short role name in Vietnamese (e.g. "NHÂN VẬT CHÍNH", "SƯ PHỤ", "NỮ CHƯỞNG MÔN", "HỆ THỐNG", "DẪN TRUYỆN") and gender m/f.
Examples of the wanted style (index<TAB>Vietnamese):
{EXAMPLES}
Return JSON list: [{{"i": index, "vi": "...", "role": "...", "gender": "m" or "f"}}] covering every input row.
Input rows (JSON): {json.dumps(rows, ensure_ascii=False)}"""
    for t in range(3):
        try:
            return json.loads(ai.gemini([{"text": prompt}], as_json=True, temperature=0.8))
        except Exception as e:
            print(ep, "translate retry", e); time.sleep(10)
    return []

titles = json.load(open("lab/in/batch/titles.json"))
for ep in sorted(os.listdir("lab/in/batch")):
    if not ep.startswith("e") or os.path.exists(f"{OUT}/{ep}.json"): continue
    segs, zh = ocr(ep)
    vi = translate(ep, segs, zh, titles.get(ep, ""))
    json.dump({"segs": segs, "zh": zh, "vi": vi}, open(f"{OUT}/{ep}.json", "w"), ensure_ascii=False, indent=0)
    print(ep, len(segs), "segs", len(zh), "ocr", len(vi), "vi", flush=True)
