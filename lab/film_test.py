"""Can Gemini draw new 16:9 scenes that keep the same 3 characters from the reference image?"""
import os, json, base64, requests
K = os.environ["GEMINI_API_KEY"]; H = {"x-goog-api-key": K}
os.makedirs("lab/out/film", exist_ok=True)
raw = requests.get("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200", headers=H, timeout=60)
open("lab/out/film/models.txt", "w").write(raw.text[:20000])
models = raw.json().get("models", [])
img_models = [m["name"] for m in models if "image" in m["name"] and "generateContent" in m.get("supportedGenerationMethods", [])]
print("image models:", img_models)
ref = base64.b64encode(open("lab/in/lodan_ref.png", "rb").read()).decode()
SCENES = {
 "s1": "Wide 16:9 cinematic shot: the same young cultivator (long black ponytail, gold hairpin with blue gem, dark navy robe with gold embroidery) sneaking at night through the same misty sect temple, hugging the same white microwave in his arms, the same chubby orange cat with red collar and gold bell following him. Funny sneaky expression.",
 "s2": "Wide 16:9 cinematic shot: the same old white-bearded elder from the reference, kneeling and bowing with both hands raised toward a glowing golden pill on a plate, dozens of disciples in white robes kneeling behind him in the temple courtyard. Comedic exaggerated awe.",
}
log = {"models": img_models, "results": {}}
for m in img_models[:3]:
    for k, prompt in SCENES.items():
        body = {"contents": [{"parts": [{"inlineData": {"mimeType": "image/png", "data": ref}},
                {"text": "Keep the exact same characters, faces, outfits and art style (Chinese donghua, painterly, vivid) as this reference image. No text, no letters. " + prompt}]}],
                "generationConfig": {"responseModalities": ["TEXT", "IMAGE"], "imageConfig": {"aspectRatio": "16:9"}}}
        try:
          r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/{m}:generateContent", headers=H, json=body, timeout=300)
        except Exception as e:
          log["results"][f"{m}|{k}"] = repr(e); continue
        ok = False
        if r.ok:
            for p in r.json().get("candidates", [{}])[0].get("content", {}).get("parts", []):
                if "inlineData" in p or "inline_data" in p:
                    p = {"inlineData": p.get("inlineData") or p.get("inline_data")}
                    fn = f"lab/out/film/{m.split('/')[-1]}_{k}.png"; open(fn, "wb").write(base64.b64decode(p["inlineData"]["data"])); ok = fn
        log["results"][f"{m}|{k}"] = ok or f"{r.status_code} {r.text[:200]}"
        print(m, k, log["results"][f"{m}|{k}"])
        if not ok and r.status_code in (400, 403, 404, 429): break
    json.dump(log, open("lab/out/film/log.json", "w"), indent=1)
json.dump(log, open("lab/out/film/log.json", "w"), indent=1)
