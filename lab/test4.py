"""Lab test 4: Gemini key works? Can it listen to a dub and review it as different viewers?"""
import base64, json, os, pathlib, subprocess, requests
OUT = pathlib.Path("lab/out"); OUT.mkdir(parents=True, exist_ok=True)
key = os.environ.get("GEMINI_API_KEY", "")
res = {"key_present": bool(key)}
B = "https://generativelanguage.googleapis.com/v1beta"
H = {"x-goog-api-key": key, "Content-Type": "application/json"}
r = requests.get(f"{B}/models?pageSize=200", headers=H, timeout=60)
res["models_status"] = r.status_code
names = [m["name"] for m in r.json().get("models", [])] if r.ok else []
res["models"] = [n for n in names if "gemini" in n]
if not r.ok:
    res["models_error"] = r.text[:300]
pick = next((m for m in ("models/gemini-3.5-flash-lite", "models/gemini-3.5-flash", "models/gemini-flash-lite-latest") if m in names), names[0] if names else None)
res["picked"] = pick
if pick:
    subprocess.run("cat out/ds1p1/ds1p1_vi_final.mp4.part* > /tmp/p1.mp4", shell=True, check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "0", "-t", "75", "-i", "/tmp/p1.mp4", "-vn", "-ac", "1", "-b:a", "64k", "/tmp/c.mp3"], check=True)
    audio = base64.b64encode(open("/tmp/c.mp3", "rb").read()).decode()
    prompt = ("Đây là 75 giây đầu một tập anime lồng tiếng Việt (giọng Bắc) cho kênh YouTube. "
              "Hãy NGHE kỹ và đóng vai 6 khán giả: học sinh 14 tuổi mê anime, sinh viên 20 tuổi khó tính, "
              "nhân viên văn phòng 30 tuổi xem lúc nghỉ trưa, mẹ bỉm 35 tuổi, chú 50 tuổi ít xem anime, "
              "và một diễn viên lồng tiếng chuyên nghiệp. Mỗi người cho điểm /10 về: cảm xúc giọng, "
              "giọng có hợp nhân vật (nam/nữ, tuổi) không, độ tự nhiên/hài hước của lời thoại, "
              "và nêu 2 chỗ cụ thể (mốc giây) cần sửa. Cuối cùng tổng hợp 5 việc nên cải thiện nhất. Trả lời tiếng Việt.")
    body = {"contents": [{"parts": [{"inline_data": {"mime_type": "audio/mp3", "data": audio}}, {"text": prompt}]}]}
    try:
        g = requests.post(f"{B}/{pick}:generateContent", headers=H, json=body, timeout=600)
        res["review_status"] = g.status_code
        res["review"] = g.json()["candidates"][0]["content"]["parts"][0]["text"] if g.ok else g.text[:800]
    except Exception as e:
        res["review"] = repr(e)
# emotional Vietnamese / English TTS from Gemini
for tm in ("models/gemini-3.8-flash-tts", "models/gemini-3.1-flash-tts-preview", "models/gemini-2.5-flash-preview-tts"):
    if tm not in names: continue
    for tag, voice, text in (("vi_shout", "Puck", "Nói bằng giọng nam thanh niên Hà Nội, hoảng hốt và gào lên: Kẻ bị báo tử lại là tôi, thằng tóc trắng!"),
                             ("vi_female", "Kore", "Nói bằng giọng nữ trẻ miền Bắc, trêu chọc vui vẻ: Kakushi bọn tôi nghiện hóng lắm."),
                             ("en_sad", "Fenrir", "Say it quietly, close to tears: History's not written in stone. It can be rewritten.")):
        body = {"contents": [{"parts": [{"text": text}]}], "generationConfig": {"responseModalities": ["AUDIO"],
                "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
        t = requests.post(f"{B}/{tm}:generateContent", headers=H, json=body, timeout=180)
        try:
            pcm = base64.b64decode(t.json()["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
            open("/tmp/t.pcm", "wb").write(pcm)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", "24000", "-ac", "1", "-i", "/tmp/t.pcm", "-b:a", "96k", str(OUT / f"gemtts_{tag}.mp3")], check=True)
            res[f"tts_{tag}"] = tm
        except Exception:
            res[f"tts_{tag}"] = f"{t.status_code} {t.text[:300]}"
    break
json.dump(res, open(OUT / "gemini.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in res.items() if k != "review"}, ensure_ascii=False)[:1500])
