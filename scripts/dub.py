"""CineVandor dub factory: one job folder -> dubbed EN + VI videos.

Steps: extract audio -> Demucs removes the original voices (keeps music/SFX)
-> ElevenLabs TTS per line with a fixed voice per character -> fit each line
into its time slot -> mix over the background -> mux with the video.
"""
import json, os, subprocess, sys, time, pathlib, requests

API = "https://api.elevenlabs.io/v1"
HAS_RUBBERBAND = "rubberband" in subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout
FEMALE = {"en": "en-US-AriaNeural|+6%|+0Hz", "vi": "vi-VN-HoaiMyNeural|+4%|+0Hz"}
KEY = os.environ.get("ELEVENLABS_API_KEY", "").strip()


def edge_tts(text, spec, dest):
    """Free Microsoft Edge voices. spec = "voice|rate|pitch"."""
    import asyncio, edge_tts as et
    voice, rate, pitch = (spec.split("|") + ["+0%", "+0Hz"])[:3]
    fallback = "en-US-GuyNeural" if voice.startswith("en-") else "vi-VN-NamMinhNeural"
    tries = [(voice, rate, pitch), (voice, rate, pitch), (fallback, rate, pitch), (fallback, "+0%", "+0Hz")]
    for attempt, (v, r, p) in enumerate(tries):
        try:
            asyncio.run(et.Communicate(text, v, rate=r, pitch=p).save(str(dest)))
            return f"{v}|{r}|{p}"
        except Exception as e:  # network hiccup or retired voice
            print("edge-tts error", v, e, flush=True)
            time.sleep(2 * (attempt + 1))
    print(f"WARNING edge-tts refused this line, left silent: {text}", flush=True)
    return None


def run(cmd):
    print("+", " ".join(map(str, cmd)), flush=True)
    subprocess.run(cmd, check=True)


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


def level_clip(src, dst, target_db=-20.0):
    """Bring one dubbed line to a steady speech level and catch harsh peaks (shouts).
    Returns the gain used; on any error copies nothing and returns None (caller keeps the old clip)."""
    try:
        out = subprocess.run(["ffmpeg", "-v", "info", "-i", str(src), "-af", "volumedetect", "-f", "null", "-"],
                             capture_output=True, text=True, check=True).stderr
        mean = float(out.split("mean_volume:")[1].split("dB")[0])
        gain = min(max(target_db - mean, -10.0), 12.0)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-af",
                        f"volume={gain:.2f}dB,alimiter=limit=0.85:attack=3:release=60:level=false",
                        "-ar", "44100", "-ac", "2", str(dst)], check=True)
        return round(gain, 1)
    except Exception as e:
        print(f"WARNING voice levelling skipped for {src}: {e}", flush=True)
        return None


def speech_clarity(inputs, filt, timeline, tmp, dur):
    """Objective check of the mix: voice level minus (ducked) background level while someone speaks, in dB.
    Higher = easier to hear the dialogue. Returns None when it cannot be measured (never breaks the job)."""
    try:
        import numpy as np
        if not filt or not filt[-1].startswith("[bgd][vo]"):
            return None
        tmp.mkdir(parents=True, exist_ok=True)
        g = filt[:-1] + [f"[bgd]atrim=end={dur:.2f},highpass=f=300,lowpass=f=4000,aformat=sample_rates=16000:channel_layouts=mono[b]",
                         f"[vo]atrim=end={dur:.2f},highpass=f=300,lowpass=f=4000,aformat=sample_rates=16000:channel_layouts=mono[v]"]
        subprocess.run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", ";".join(g),
                        "-map", "[b]", "-t", f"{dur:.2f}", "-f", "f32le", str(tmp / "b.raw"),
                        "-map", "[v]", "-t", f"{dur:.2f}", "-f", "f32le", str(tmp / "v.raw")],
                       check=True, timeout=max(300, 4 * dur))  # 07/12: once ran 32 min and filled the disk (~100 GB)
        b = np.fromfile(tmp / "b.raw", dtype=np.float32)
        v = np.fromfile(tmp / "v.raw", dtype=np.float32)
        snr = []
        for st, en, _ in timeline:
            i, j = int(st * 16000), int(en * 16000)
            if j - i < 1600 or j > min(len(b), len(v)):
                continue
            pv, pb = float(np.mean(v[i:j] ** 2)), float(np.mean(b[i:j] ** 2))
            if pv > 1e-9:
                snr.append(10 * np.log10(pv / max(pb, 1e-9)))
        if not snr:
            return None
        snr = np.array(snr)
        return {"median_db": round(float(np.median(snr)), 1), "worst10_db": round(float(np.percentile(snr, 10)), 1),
                "lines_under_6db": int((snr < 6).sum()), "lines": len(snr)}
    except Exception as e:
        print(f"WARNING speech clarity not measured: {str(e)[:300]}", flush=True)
        return None
    finally:
        for f in ("b.raw", "v.raw"):
            try:
                (tmp / f).unlink()
            except Exception:
                pass


def tts(text, voice, model, lang, dest, fallback):
    if not KEY:
        raise SystemExit("Repo secret ELEVENLABS_API_KEY is empty: add it in Settings > Secrets and variables > Actions")
    body = {"text": text, "model_id": model, "language_code": lang,
            "voice_settings": {"stability": 0.4, "similarity_boost": 0.8, "style": 0.5}}
    for attempt in range(4):
        r = requests.post(f"{API}/text-to-speech/{voice}?output_format=mp3_44100_128",
                          headers={"xi-api-key": KEY}, json=body, timeout=120)
        if r.ok:
            dest.write_bytes(r.content)
            return voice
        print(f"TTS error {r.status_code} voice={voice}: {r.text[:300]}", flush=True)
        if r.status_code == 401:
            raise SystemExit("ElevenLabs key missing or invalid: set repo secret ELEVENLABS_API_KEY")
        if r.status_code in (400, 404) and voice != fallback:
            voice = fallback  # library voice not usable via API -> fall back, logged
            continue
        if r.status_code == 400 and "language_code" in body:
            body.pop("language_code")
            continue
        time.sleep(5 * (attempt + 1))
    raise SystemExit(f"TTS failed for: {text}")


def ts_srt(t):
    ms = int(round(t * 1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def ts_ass(t):
    cs = int(round(t * 100)); h, cs = divmod(cs, 360000); m, cs = divmod(cs, 6000); s, cs = divmod(cs, 100)
    return f"{h}:{m:02}:{s:02}.{cs:02}"


def write_srt(timeline, path):
    rows = []
    for i, (a, b, text) in enumerate(timeline):
        nxt = timeline[i + 1][0] if i + 1 < len(timeline) else b + 1
        end = min(b + 0.25, nxt - 0.02) if nxt > a else b
        rows.append(f"{i + 1}\n{ts_srt(a)} --> {ts_srt(end)}\n{text}\n")
    pathlib.Path(path).write_text("\n".join(rows), encoding="utf-8")


def write_ass(timeline, path, video, cards=(), lang="en", band=None, above=None):
    """Subtitles sit where the partner's burned-in Chinese subtitles were (bottom band)."""
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height", "-of", "csv=p=0:s=x", str(video)],
                         capture_output=True, text=True, check=True).stdout.strip()
    w, h = map(int, out.split("x"))
    size, mv = round(h * 0.06), round(h * 0.075)
    if above:  # leave the original video untouched: sit just above the partner's Chinese subtitle strip
        size, mv = round(h * 0.058), round(h - above[0] + 4)
    if band:  # sit exactly on the blurred strip that hides the partner's Chinese subtitles
        by, bh = band
        size = max(size, round(bh * 0.72)); mv = max(2, round(h - (by + bh) + (bh - size) / 2 - 2))
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,DejaVu Sans,{size},&H00FFFFFF,&H000000FF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,{max(2, round(size*0.09))},1,2,{round(w*0.06)},{round(w*0.06)},{mv},1
Style: Card,DejaVu Sans,{round(h*0.05)},&H00FFFFFF,&H000000FF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,{max(2, round(h*0.004))},2,8,10,10,10,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    for i, (a, b, text) in enumerate(timeline):
        nxt = timeline[i + 1][0] if i + 1 < len(timeline) else b + 1
        end = min(b + 0.25, nxt - 0.02) if nxt > a else b
        t = text.replace("{", "(").replace("}", ")")
        ev.append(f"Dialogue: 0,{ts_ass(a)},{ts_ass(end)},Default,,0,0,0,,{t}")
    for c in cards:  # translated name/title cards over the blurred Chinese ones
        txt = c.get(lang, c.get("en", ""))
        fs = c.get("fs", 0.05)
        longest = max(len(t) for t in txt.split("\\N"))
        tw = longest * h * fs * 0.55
        cx = c.get("cx", c["x"] + c["w"] / 2)
        cx = min(max(cx, tw / 2 + 20), w - tw / 2 - 20)
        if "cy" in c:
            cy = c["cy"]
        else:
            nl = txt.count("\\N") + 1
            cy = c["y"] + c["h"] / 2 - h * fs * nl / 2 if c.get("center") else c["y"] + c["h"] / 2 - h * 0.025
        ev.append(f"Dialogue: 1,{ts_ass(c['start'])},{ts_ass(c['end'])},Card,,0,0,0,,"
                  f"{{\\fad(150,150)\\fs{round(h * fs)}\\pos({cx:.0f},{cy:.0f})}}{txt}")
    pathlib.Path(path).write_text(head + "\n".join(ev) + "\n", encoding="utf-8")


def polish(src, dst, hook):
    """Cold-open hook (best moment first) + 1080p upscale with sharpening. Low-memory: encode parts, then join."""
    up = "scale=1920:1080:flags=lanczos,unsharp=5:5:0.7:5:5:0.0,eq=saturation=1.08:contrast=1.04,format=yuv420p,fps=30"
    enc = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]
    dst = pathlib.Path(dst)
    main_part = dst.with_name(dst.stem + "_main.mp4")
    run(["ffmpeg", "-y", "-v", "error", "-i", src, "-vf", up, *enc, main_part])
    if not hook:
        main_part.replace(dst)
        return
    a, b = float(hook["start"]), float(hook["end"])
    d = b - a
    hook_part = dst.with_name(dst.stem + "_hook.mp4")
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{a}", "-t", f"{d}", "-i", src,
         "-vf", f"{up},fade=t=out:st={d-0.25:.2f}:d=0.25:color=white",
         "-af", f"afade=t=out:st={d-0.3:.2f}:d=0.3", *enc, hook_part])
    lst = dst.with_name(dst.stem + "_list.txt")
    lst.write_text(f"file '{hook_part.name}'\nfile '{main_part.name}'\n")
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy",
         "-movflags", "+faststart", dst])
    for f in (hook_part, main_part, lst):
        f.unlink()


_CB = {}


def cut(src, a, b, dst):
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{max(a,0):.2f}", "-to", f"{b:.2f}", "-i", str(src),
         "-ac", "1", "-ar", "24000", str(dst)])


def build_refs(job, vocals, work):
    """Per-line and per-character voice references cut from the ORIGINAL voices (Demucs vocals stem)."""
    refs = work / "refs"; refs.mkdir(exist_ok=True)
    line_refs, by_spk = {}, {}
    for i, ln in enumerate(job["lines"]):
        a, b = ln["start"], ln.get("zh_end", ln["start"] + 2.0)
        f = refs / f"line_{i:03d}.wav"; cut(vocals, a, b, f)
        line_refs[i] = (f, b - a)
        by_spk.setdefault(ln["speaker"], []).append((b - a, f))
    char_refs = {}
    for spk, items in by_spk.items():
        items.sort(reverse=True)
        chosen, total = [], 0.0
        for d, f in items:
            chosen.append(f); total += d
            if total >= 9: break
        lst = refs / f"{spk}.txt"
        lst.write_text("".join(f"file '{c.resolve()}'\n" for c in chosen))
        out = refs / f"char_{spk}.wav"
        run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(out)])
        char_refs[spk] = out
    return line_refs, char_refs


def chatterbox_tts(text, ref, dest, exaggeration):
    import torchaudio as ta
    if "tts" not in _CB:
        from chatterbox.tts import ChatterboxTTS
        _CB["tts"] = ChatterboxTTS.from_pretrained(device="cpu")
    m = _CB["tts"]
    wav = m.generate(text, audio_prompt_path=str(ref), exaggeration=exaggeration, cfg_weight=0.5)
    ta.save(str(dest), wav, m.sr)


def chatterbox_vc(src, ref, dest):
    import torchaudio as ta
    if "vc" not in _CB:
        from chatterbox.vc import ChatterboxVC
        _CB["vc"] = ChatterboxVC.from_pretrained("cpu")
    m = _CB["vc"]
    wav = m.generate(audio=str(src), target_voice_path=str(ref))
    ta.save(str(dest), wav, m.sr)


def keep_non_dialogue(vocals, job, dst):
    """Original laughs/shouts/breaths outside the dialogue windows are kept."""
    wins = "+".join(f"between(t,{max(l['start']-0.15,0):.2f},{l.get('zh_end', l['start']+2)+0.25:.2f})"
                    for l in job["lines"])
    run(["ffmpeg", "-y", "-v", "error", "-i", str(vocals), "-af", f"volume=0:enable='{wins}'", str(dst)])


def trim_silence(src, dst):
    """Cut the silence TTS/voice conversion leaves at both ends (it was adding ~1 s of lag per line)."""
    sr = "silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.03"
    run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-af", f"{sr},areverse,{sr},areverse", str(dst)])
    try:
        if duration(dst) < 0.15:
            raise ValueError
    except Exception:
        run(["ffmpeg", "-y", "-v", "error", "-i", str(src), str(dst)])
    return dst


def median_f0(path):
    """Median pitch (Hz) of the original line voice; 0 if unvoiced. Used to pick a female or male base voice."""
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", "16000",
                          "-af", "highpass=f=70,lowpass=f=1000", "-f", "f32le", "-"], capture_output=True).stdout
    x = np.frombuffer(raw, dtype=np.float32)
    win, hop, lo, hi = 640, 160, 16000 // 420, 16000 // 70
    if len(x) < win * 2:
        return 0.0
    frames = np.stack([x[i:i + win] for i in range(0, len(x) - win, hop)])
    e = (frames ** 2).mean(1)
    f0s = []
    for fr in frames[e > np.percentile(e, 50)]:
        fr = fr - fr.mean()
        ac = np.correlate(fr, fr, "full")[win - 1:]
        if ac[0] <= 0:
            continue
        ac = ac / ac[0]
        k = lo + int(np.argmax(ac[lo:hi]))
        if ac[k] > 0.45:
            f0s.append(16000 / k)
    return float(np.median(f0s)) if len(f0s) >= 5 else 0.0


def speech_windows(vocals, job):
    """Find where each original line is actually spoken (onset/offset, 10 ms precision) from the vocals stem."""
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(vocals), "-ac", "1", "-ar", "16000",
                          "-af", "highpass=f=200,lowpass=f=4000", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, dtype=np.float32)
    hop = 160
    n = len(x) // hop
    db = 20 * np.log10(np.sqrt((x[: n * hop].reshape(n, hop) ** 2).mean(1)) + 1e-9)
    db = np.convolve(db, np.ones(3) / 3, mode="same")
    thr = np.percentile(db, 55) + 3
    voiced = db > thr
    # bridge pauses shorter than 0.3 s inside a sentence
    i = 0
    while i < n:
        if not voiced[i]:
            j = i
            while j < n and not voiced[j]:
                j += 1
            if 0 < i and j < n and j - i < 30:
                voiced[i:j] = True
            i = j
        else:
            i += 1
    # runs of speech
    runs, i = [], 0
    while i < n:
        if voiced[i]:
            j = i
            while j < n and voiced[j]:
                j += 1
            if j - i >= 12:
                runs.append((i / 100, j / 100))
            i = j
        else:
            i += 1
    wins, prev_end = [], 0.0
    lines = job["lines"]
    for k, ln in enumerate(lines):
        lo = max(ln["start"] - 0.8, prev_end)
        nxt = lines[k + 1]["start"] if k + 1 < len(lines) else n / 100
        hi = min(ln.get("zh_end", ln["start"] + 2) + 0.4, nxt + 0.3)
        inside = [(max(a, lo), min(b, hi)) for a, b in runs if b > lo and a < hi]
        inside = [(a, b) for a, b in inside if b - a >= 0.12]
        if inside and inside[-1][1] - inside[0][0] >= 0.3:
            on, off = inside[0][0], inside[-1][1]
        else:
            on, off = ln["start"], ln.get("zh_end", ln["start"] + 2)
        wins.append((round(float(on), 2), round(float(off), 2)))
        prev_end = off
    return wins


def main(job_dir):
    job_dir = pathlib.Path(job_dir)
    job = json.loads((job_dir / "job.json").read_text())
    work = pathlib.Path("work") / job["episode"]
    work.mkdir(parents=True, exist_ok=True)
    out_dir = pathlib.Path("out") / job["episode"]
    out_dir.mkdir(parents=True, exist_ok=True)
    video = job_dir / job["video"]

    # 1) background without voices
    run(["ffmpeg", "-y", "-v", "error", "-i", video, "-vn", "-ac", "2", "-ar", "44100", work / "orig.wav"])
    sep_tool = "demucs"
    stem_vocals = None  # keep_original + stem_duck: original voices on their own track, ducked hard under the dub
    if job.get("keep_original"):  # voice-over style: keep the original soundtrack (Chinese voices too), duck it under the dub
        bg, vocals, sep_tool = work / "orig.wav", work / "orig.wav", "none (original audio kept)"
        if job.get("stem_duck"):  # audience panel (sq1/sq2): "the original audio drowns the Vietnamese voice"
            try:
                from team import separator
                inst, voc, tool = separator.separate(work / "orig.wav", work)
                if pathlib.Path(inst).exists() and pathlib.Path(voc).exists():
                    bg, stem_vocals = inst, voc
                    if job.get("stem_clean_refs", True):  # casting, emotion listener, lip windows, clone refs hear clean voices
                        vocals = voc
                    sep_tool = f"original kept, voices ducked separately ({tool})"
            except Exception as e:
                print("WARNING stem_duck separation failed, keeping the classic voice-over mix:", e, flush=True)
    elif job.get("team") and job["team"].get("separator", "roformer") == "roformer":
        from team import separator
        bg, vocals, sep_tool = separator.separate(work / "orig.wav", work)
    else:
        run([sys.executable, "-m", "demucs", "--two-stems=vocals", "-n", "htdemucs", "-o", work / "sep", work / "orig.wav"])
        bg = work / "sep" / "htdemucs" / "orig" / "no_vocals.wav"
        vocals = work / "sep" / "htdemucs" / "orig" / "vocals.wav"
    print("voice removal:", sep_tool, flush=True)
    if job.get("analyze_only"):
        run(["ffmpeg", "-y", "-v", "error", "-i", str(vocals), "-ac", "1", "-ar", "16000", out_dir / "vocals_16k.flac"])
        (out_dir / "report.json").write_text(json.dumps({"analyze_only": True}))
        return
    engines = job.get("engines", {})
    if job.get("keep_laughs", False):
        kept = work / "kept_vocals.wav"
        keep_non_dialogue(vocals, job, kept)
        bg2 = work / "bg_plus_laughs.wav"
        run(["ffmpeg", "-y", "-v", "error", "-i", str(bg), "-i", str(kept), "-filter_complex",
             "[0:a][1:a]amix=inputs=2:normalize=0:duration=first[a]", "-map", "[a]", str(bg2)])
        bg = bg2
    wins = speech_windows(vocals, job) if job.get("lip_timing", False) else None
    line_refs, char_refs = ({}, {})
    if any(e.startswith("chatterbox") or "+vc" in e or e == "team" for e in engines.values()):
        line_refs, char_refs = build_refs(job, vocals, work)
    team_info, spk, speakers, notes = None, {}, {}, {}
    if job.get("team"):  # the AI team: casting -> emotion coach -> script writer (voices + audience panel below)
        from team import ai, casting, listener, writer, reviewer
        from team import voices as tvoices
        try:
            spk, speakers = casting.cast(vocals, job["lines"], work, median_f0)
        except Exception as e:
            print("WARNING casting skipped:", e, flush=True)
        if ai.has_gemini():
            notes = listener.listen(vocals, job["lines"], work)
        if ai.has_gemini() or ai.has_openrouter() or ai.has_groq():
            if job["team"].get("rewrite", True):
                new_lines = writer.write(job["lines"], notes, spk, speakers)
                for i, ln in enumerate(job["lines"]):
                    if i in new_lines:
                        for lg in ("en", "vi"):
                            if new_lines[i].get(lg):
                                ln["draft_" + lg] = ln.get(lg, "")
                                ln[lg] = new_lines[i][lg].strip()
        for c, sp in speakers.items():
            votes = [notes[i]["gender"] for i, cc in spk.items() if cc == c and notes.get(i, {}).get("gender") in ("m", "f")]
            fem = sp.get("female_share")
            if fem is not None and (fem >= 0.7 or fem <= 0.3) and not (0 < sp["f0"] <= 160 or sp["f0"] >= 260):
                sp["gender"] = "f" if fem >= 0.7 else "m"
            elif sp["f0"] >= 235:
                sp["gender"] = "f"
            elif 0 < sp["f0"] <= 170:
                sp["gender"] = "m"
            elif votes:
                sp["gender"] = max(("m", "f"), key=votes.count)
            if len(speakers) > 1 and 170 < sp["f0"] < 235:  # unclear: compare with the other characters
                others = [o["f0"] for k, o in speakers.items() if k != c and o["lines"] >= 3]
                if others and sp["lines"] >= 3 and sp["f0"] < max(others) - 40:
                    sp["gender"] = "m"
        for i, ln in enumerate(job["lines"]):
            g = ln.get("gender") or (speakers.get(spk.get(i), {}) or {}).get("gender")
            if notes.get(i, {}).get("gender") in ("m", "f") and (g is None or (speakers.get(spk.get(i), {}) or {}).get("lines", 0) <= 2):
                g = notes[i]["gender"]
            ln["gender"] = g or "m"
        if job["team"].get("keep_laughs", True):  # real laughs/cries back in, no Chinese words
            from team import events
            try:
                spans = events.find_laughs(vocals, job["lines"], work)
                lt = events.laugh_track(vocals, spans, work / "laughs.wav")
                if lt:
                    bg2 = work / "bg_plus_laughs.wav"
                    run(["ffmpeg", "-y", "-v", "error", "-i", str(bg), "-i", str(lt), "-filter_complex",
                         "[0:a][1:a]amix=inputs=2:normalize=0:duration=first[a]", "-map", "[a]", str(bg2)])
                    bg = bg2
                print("laughs kept:", spans, flush=True)
            except Exception as e:
                print("WARNING laugh keeping skipped:", e, flush=True)
        team_info = {"separator": sep_tool, "speakers": {str(k): v for k, v in speakers.items()}, "line_speaker": {str(k): v for k, v in spk.items()},
                     "notes": {str(k): v for k, v in notes.items()},
                     "script": [{k: l.get(k) for k in ("start", "en", "vi", "draft_en", "draft_vi", "gender")} for l in job["lines"]]}
        (out_dir / "team.json").write_text(json.dumps(team_info, ensure_ascii=False, indent=1))

    lines = job["lines"]
    engine = job.get("engine", "elevenlabs")
    print("engine:", engine, flush=True)
    report, f0s = {}, {}
    for lang in [l for l in ("en", "vi") if l in job.get("engines", {"en": 1, "vi": 1})]:
        eng = engines.get(lang, engine)
        voices = job["edge_voices" if eng.startswith("edge") else "voices"][lang] if eng not in ("chatterbox", "team", "human", "vieneu_cast") else {}
        hum = {}
        if eng == "human":  # the user's own recordings, matched to lines and styled per character
            from team import human
            hum = human.prepare(job_dir, lines, work, HAS_RUBBERBAND)
        clips, used, prev_end, skipped, timeline, genders = [], {}, 0.0, [], [], {}
        peaks_left = job.get("team", {}).get("peak_limit", 25) if job.get("team") else 0
        tags_left = [int(job.get("team", {}).get("nonverbal_limit", 12)) if job.get("team") else 0]  # VieNeu [cười]/[thở dài]
        mos, gains = {}, {}
        gem_cast, gem_fail = None, 0
        genders_guess = {}
        for j, l in enumerate(lines):
            genders_guess.setdefault(spk.get(j, -1), l.get("gender", "m"))
        for i, ln in enumerate(lines):
            raw = work / f"{lang}_{i:03d}.mp3"
            if eng == "team":
                gender = ln.get("gender", "m")
                genders[i] = gender
                note = notes.get(i, {})
                inten = float(note.get("intensity", 0.5) or 0.5)
                c = spk.get(i)
                ref = speakers[c]["ref"] if c in speakers else (line_refs.get(i) or (None,))[0]
                raw = work / f"{lang}_{i:03d}_team.wav"
                try:
                    if ref is None:
                        raise ValueError("no voice sample for this line")
                    if lang == "vi" and job["team"].get("voice") == "gemini" and gem_fail < 4 and ai.has_gemini():
                        if gem_cast is None:
                            info = {}
                            for j in range(len(lines)):
                                cj = spk.get(j, -1)
                                if cj not in info:
                                    info[cj] = {"gender": lines[j].get("gender") or genders_guess.get(cj, "m"),
                                                "age": (notes.get(j, {}) or {}).get("age", "young")}
                            ages = {}
                            for j, nj in notes.items():
                                ages.setdefault(spk.get(j, -1), []).append(str((nj or {}).get("age", "young")).lower())
                            for cj, a in ages.items():
                                if cj in info:
                                    info[cj]["age"] = "old" if sum(x in ("old", "elderly", "senior") for x in a) > len(a) / 2 else "young"
                            gem_cast = tvoices.cast(info)
                            print("gemini cast:", gem_cast, info, flush=True)
                            used["cast"] = {str(k): v for k, v in gem_cast.items()}
                        cj = spk.get(i, -1)
                        win = (ln.get("zh_end", ln["start"] + 2) - ln["start"])
                        try:
                            tvoices.gemini_line(ln[lang], gem_cast.get(cj, "Puck"), note, gender,
                                                "old" if str(note.get("age", "")).lower() in ("old", "elderly") else "young", raw, win)
                            gem_fail = 0
                            used.setdefault(lang, "gemini-tts cast (one voice per character)")
                            if job["team"].get("quality_check", True):
                                from team import quality
                                q = quality.score(raw)
                                if q is not None:
                                    mos[i] = round(q, 2)
                            raise StopIteration
                        except StopIteration:
                            raise
                        except Exception as e:
                            gem_fail += 1
                            print(f"WARNING gemini line {i} failed ({gem_fail}): {str(e)[:160]}", flush=True)
                    if peaks_left > 0 and note.get("emotion") in tvoices.PEAK and inten >= 0.75 and ai.has_gemini():
                        pk = work / f"{lang}_{i:03d}_peak.wav"
                        tvoices.peak(lang, ln[lang], note, gender, pk)
                        chatterbox_vc(pk, ref, raw)
                        peaks_left -= 1
                        used[f"line{i}"] = "gemini-tts peak -> vc(character)"
                    else:
                        def take(dst):
                            if lang == "vi":
                                tag = tvoices.nonverbal_tag(note, ln[lang]) if job["team"].get("vi_nonverbal") \
                                    and tags_left[0] > 0 else None
                                if tag:  # VieNeu laughs/sighs before the line; any error -> the plain line as before
                                    try:
                                        tvoices.vieneu(f"{tag} {ln[lang]}", ref, dst)
                                        tags_left[0] -= 1
                                        used[f"line{i}_nonverbal"] = tag
                                        return
                                    except Exception as e:
                                        print(f"WARNING nonverbal tag line {i} failed: {str(e)[:160]}", flush=True)
                                tvoices.vieneu(ln[lang], ref, dst)
                            else:
                                tvoices.chatterbox(ln[lang], ref, dst, inten)
                        take(raw)
                        used.setdefault(lang, "vieneu(clone of character)" if lang == "vi" else "chatterbox(clone of character)")
                        if job["team"].get("quality_check", True):
                            from team import quality
                            q = quality.score(raw)
                            if q is not None and q < job["team"].get("min_mos", 2.4):  # sounds broken: one retake, keep the better
                                alt = raw.with_name(raw.stem + "_retake.wav"); take(alt)
                                q2 = quality.score(alt)
                                if q2 is not None and q2 > q:
                                    raw, q = alt, q2
                            if q is not None:
                                mos[i] = round(q, 2)
                except StopIteration:
                    pass
                except Exception as e:
                    print(f"WARNING team voice fell back to edge for line {i}: {e}", flush=True)
                    spec = FEMALE[lang] if gender == "f" else job.get("edge_voices", {}).get(lang, {}).get(ln["speaker"]) or \
                        ("vi-VN-NamMinhNeural|+4%|+0Hz" if lang == "vi" else "en-US-AndrewNeural|+6%|+0Hz")
                    raw = work / f"{lang}_{i:03d}.mp3"
                    if edge_tts(ln[lang], spec, raw) is None:
                        skipped.append(i)
                        continue
                    if ref is not None:
                        try:
                            conv = raw.with_name(raw.stem + "_vc.wav"); chatterbox_vc(raw, ref, conv); raw = conv
                        except Exception:
                            pass
            elif eng == "vieneu_cast":  # one native Vietnamese preset voice per character role
                genders[i] = ln.get("gender", "m")
                cast_map = job.get("cast", {})
                vname = cast_map.get(ln.get("role", ""), cast_map.get("_f" if genders[i] == "f" else "_m", "Adam bựa"))
                raw = work / f"{lang}_{i:03d}.wav"
                try:
                    from team import voices as tvoices
                    tvoices.vieneu_preset(ln[lang], vname, raw)
                    used.setdefault(lang, "VieNeu preset cast: " + ", ".join(f"{k}={v}" for k, v in cast_map.items()))
                    pfx = job.get("voice_fx", {})
                    chain = []
                    if pfx.get("pitch") and HAS_RUBBERBAND:
                        chain.append(f"rubberband=pitch={2 ** (pfx['pitch'] / 12):.4f}:formant=preserved")
                    if pfx.get("eq"):
                        chain.append(pfx["eq"])
                    if chain:
                        styled = work / f"{lang}_{i:03d}_fx.wav"
                        run(["ffmpeg", "-y", "-v", "error", "-i", raw, "-af", ",".join(chain), styled])
                        raw = styled
                except Exception as e:
                    print(f"WARNING vieneu_cast line {i}: {e}", flush=True)
                    raw = work / f"{lang}_{i:03d}.mp3"
                    if edge_tts(ln[lang], "vi-VN-HoaiMyNeural|+4%|+0Hz" if genders[i] == "f" else "vi-VN-NamMinhNeural|+4%|+0Hz", raw) is None:
                        skipped.append(i)
                        continue
            elif eng == "human":
                genders[i] = ln.get("gender", "m")
                if i in hum:
                    raw = hum[i]
                    used.setdefault(lang, "human recording (styled per character)")
                else:
                    raw = work / f"{lang}_{i:03d}.mp3"
                    if edge_tts(ln[lang], "vi-VN-NamMinhNeural|+4%|+0Hz", raw) is None:
                        skipped.append(i)
                        continue
                    used[f"line{i}"] = "edge (no recording matched)"
            elif eng == "chatterbox":
                lref, ldur = line_refs[i]
                ref = lref if ldur >= 2.5 else char_refs[ln["speaker"]]
                raw = raw.with_name(raw.stem + "_tts.wav")
                chatterbox_tts(ln[lang], ref, raw, job.get("exaggeration", 0.6))
                used[ln["speaker"]] = "chatterbox(clone of original line)" if ref == lref else "chatterbox(clone of character)"
            elif eng.startswith("edge"):
                spec = voices[ln["speaker"]]
                gender = ln.get("gender")
                if gender is None and i in line_refs and job.get("auto_gender", True):
                    f0s.setdefault(i, median_f0(line_refs[i][0]))
                    gender = "f" if f0s[i] >= job.get("female_f0", 195) else "m"
                if gender == "f":
                    spec = job.get("edge_voices_female", {}).get(lang) or FEMALE[lang]
                genders[i] = gender
                got = edge_tts(ln[lang], spec, raw)
                if got is None:
                    skipped.append(i)
                    continue
                used[ln["speaker"]] = got
                if eng.endswith("+vcline"):
                    conv = raw.with_name(raw.stem + "_vc.wav")
                    lref, ldur = line_refs[i]
                    if ldur < 1.5:
                        lref = work / "refs" / f"wide_{i:03d}.wav"
                        cut(vocals, ln["start"] - 0.4, ln.get("zh_end", ln["start"] + 1) + 0.4, lref)
                    try:
                        if duration(lref) < 0.3:
                            raise ValueError("reference too short")
                        chatterbox_vc(raw, lref, conv)
                        raw = conv
                        used[ln["speaker"]] = got + " -> vc(original line voice)"
                    except Exception as e:  # e.g. line at the very end of a truncated video
                        print(f"WARNING voice conversion skipped for line {i}: {e}", flush=True)
                elif eng.endswith("+vc"):
                    conv = raw.with_name(raw.stem + "_vc.wav")
                    chatterbox_vc(raw, char_refs[ln["speaker"]], conv)
                    raw = conv
                    used[ln["speaker"]] = got + " -> vc(original voice)"
            else:
                used[ln["speaker"]] = tts(ln[lang], voices[ln["speaker"]], job["model_id"], lang,
                                          raw, job["fallback_voice"])
            nxt = lines[i + 1]["start"] if i + 1 < len(lines) else job["duration"]
            raw = trim_silence(raw, work / f"{lang}_{i:03d}_trim.wav")
            d = duration(raw)
            if wins:
                on, off = wins[i]
                nxt_on = wins[i + 1][0] if i + 1 < len(lines) else job["duration"]
                start = max(on - job.get("lead_in", 0.15), prev_end + 0.03, 0.0)
                target = max(off - start, 0.35)
                # stretch or squeeze to fill the original speaking time; never run into the next line
                speed = min(max(d / target, 0.82), 1.3)
                if start + d / speed > nxt_on - 0.03:
                    speed = min(max(d / max(nxt_on - 0.03 - start, 0.3), speed), 1.45)
            else:
                start = max(ln["start"], prev_end + 0.05)
                slot = max(nxt - start - 0.08, 0.8)
                speed = min(max(d / slot, 1.0), 1.2)
            fit = work / f"{lang}_{i:03d}.wav"
            filt = (f"rubberband=tempo={speed:.3f}:pitchq=quality:formant=preserved" if HAS_RUBBERBAND
                    else (f"atempo={speed:.3f}" if speed >= 0.5 else "atempo=0.5"))
            run(["ffmpeg", "-y", "-v", "error", "-i", raw, "-af", filt, "-ar", "44100", "-ac", "2", fit])
            if job.get("level_voices"):  # same loudness for every line (audience panel: "volume up and down")
                lv = work / f"{lang}_{i:03d}_lvl.wav"
                g = level_clip(fit, lv, job.get("voice_level_db", -20.0))
                if g is not None:
                    fit = lv
                    gains[i] = g
            prev_end = start + d / speed
            clips.append((start, fit, round(prev_end - (wins[i][1] if wins else nxt), 2)))
            timeline.append((start, prev_end, ln[lang]))
        # 2) mix voices over background
        lvl = bool(job.get("level_voices"))
        inputs, filt = ["-i", str(bg)], [f"[0:a]volume={job.get('bg_volume', 0.7 if lvl else 0.85)}[bg]"]
        for k, (st, f, _) in enumerate(clips, start=1):
            inputs += ["-i", str(f)]
            ms = int(st * 1000)
            filt.append(f"[{k}:a]adelay={ms}|{ms}[v{k}]")
        vmix = "".join(f"[v{k}]" for k in range(1, len(clips) + 1))
        smart = bool(job.get("smart_mix")) and job.get("duck", True) and bool(clips)
        stem = stem_vocals is not None and job.get("duck", True) and bool(clips)
        if stem:  # music/SFX ducked gently, original (Chinese) voices ducked ~20 dB only while the dub speaks
            smart = False
            ov = len(clips) + 1
            inputs += ["-i", str(stem_vocals)]
            filt.append(f"{vmix}amix=inputs={len(clips)}:normalize=0,apad[vm]")
            filt.append("[vm]asplit=3[vk1][vk2][vo]")
            filt.append(f"[{ov}:a]volume={job.get('orig_voice_volume', 0.9)}[ov]")
            filt.append("[ov][vk1]sidechaincompress=threshold=0.004:ratio=20:attack=5:release=300:makeup=1[ovd]")
            filt.append("[bg][vk2]sidechaincompress=threshold=0.03:ratio=4:attack=15:release=350:makeup=1[bgi]")
            filt.append("[bgi][ovd]amix=inputs=2:normalize=0[bgd]")
            filt.append("[bgd][vo]amix=inputs=2:normalize=0:duration=first,loudnorm=I=-14:TP=-1.5:LRA=11[a]")
        elif smart:  # speech-band ducking + tamed SFX peaks (audience panel: "music/fight noise drowns the voices")
            filt[0] = (f"[0:a]volume={job.get('bg_volume', 0.75)},"
                       "acompressor=threshold=0.1:ratio=3:attack=5:release=250:makeup=1[bg]")
            filt.append(f"{vmix}amix=inputs={len(clips)}:normalize=0,apad[vm]")
            filt.append("[vm]asplit=4[vk1][vk2][vk3][vo]")
            filt.append("[bg]acrossover=split=300 4000:order=4th[blo][bmid][bhi]")
            # the 300 Hz-4 kHz band carries speech intelligibility: duck it hard; keep bass rumble and sparkle
            filt.append("[bmid][vk1]sidechaincompress=threshold=0.006:ratio=16:attack=8:release=350:makeup=1[dmid]")
            filt.append("[blo][vk2]sidechaincompress=threshold=0.02:ratio=3:attack=15:release=400:makeup=1[dlo]")
            filt.append("[bhi][vk3]sidechaincompress=threshold=0.02:ratio=4:attack=10:release=400:makeup=1[dhi]")
            filt.append("[dlo][dmid][dhi]amix=inputs=3:normalize=0[bgd]")
            filt.append("[bgd][vo]amix=inputs=2:normalize=0:duration=first,loudnorm=I=-14:TP=-1.5:LRA=9[a]")
        elif job.get("duck", True) and clips:
            filt.append(f"{vmix}amix=inputs={len(clips)}:normalize=0,apad[vm]")
            filt.append("[vm]asplit=2[vk][vo]")
            duck = ("threshold=0.015:ratio=8:attack=10:release=400:makeup=1" if lvl
                    else "threshold=0.03:ratio=5:attack=15:release=350:makeup=1")
            filt.append(f"[bg][vk]sidechaincompress={duck}[bgd]")
            filt.append("[bgd][vo]amix=inputs=2:normalize=0:duration=first,loudnorm=I=-14:TP=-1.5:LRA=11[a]")
        else:
            filt.append(f"[bg]{vmix}amix=inputs={len(clips)+1}:normalize=0:duration=first,loudnorm=I=-14:TP=-1.5:LRA=11[a]")
        vin, vfc = [], []
        for k, (st, f, _) in enumerate(clips):
            vin += ["-i", str(f)]
            ms = int(st * 1000)
            vfc.append(f"[{k}:a]adelay={ms}|{ms}[w{k}]")
        if clips:
            vfc.append("".join(f"[w{k}]" for k in range(len(clips))) +
                       f"amix=inputs={len(clips)}:normalize=0,apad=whole_dur={job['duration']}[v]")
            run(["ffmpeg", "-y", "-v", "error", *vin, "-filter_complex", ";".join(vfc), "-map", "[v]",
                 "-ac", "1", "-ar", "24000", str(out_dir / f"{job['episode']}_{lang}_voice.flac")])
        mix = work / f"mix_{lang}.wav"
        try:
            run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", ";".join(filt), "-map", "[a]", mix])
            mix_mode = "stem_duck" if stem else ("smart" if smart else "classic")
        except Exception as e:
            if not (smart or stem):
                raise
            print(f"WARNING {'stem_duck' if stem else 'smart_mix'} failed ({e}); falling back to the classic mix", flush=True)
            if stem:  # back to the untouched original soundtrack
                inputs = ["-i", str(work / "orig.wav")] + inputs[2:-2]
                stem = False
            filt = [f"[0:a]volume={job.get('bg_volume', 0.7 if lvl else 0.85)}[bg]"] + \
                   [f for f in filt if f.startswith("[") and "adelay" in f]
            filt.append(f"{vmix}amix=inputs={len(clips)}:normalize=0,apad[vm]")
            filt.append("[vm]asplit=2[vk][vo]")
            filt.append("[bg][vk]sidechaincompress=threshold=0.03:ratio=5:attack=15:release=350:makeup=1[bgd]")
            filt.append("[bgd][vo]amix=inputs=2:normalize=0:duration=first,loudnorm=I=-14:TP=-1.5:LRA=11[a]")
            run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", ";".join(filt), "-map", "[a]", mix])
            mix_mode = "classic(fallback)"
        clarity = speech_clarity(inputs, filt, timeline, work / f"clarity_{lang}", job["duration"])
        if clarity is not None and mix_mode == "smart":  # same lines through the classic mix, for comparison
            cf = [f"[0:a]volume={job.get('bg_volume', 0.7 if lvl else 0.85)}[bg]"] + [f for f in filt if "adelay" in f]
            cf += [f"{vmix}amix=inputs={len(clips)}:normalize=0,apad[vm]", "[vm]asplit=2[vk][vo]",
                   "[bg][vk]sidechaincompress=" + ("threshold=0.015:ratio=8:attack=10:release=400:makeup=1" if lvl
                                                   else "threshold=0.03:ratio=5:attack=15:release=350:makeup=1") + "[bgd]",
                   "[bgd][vo]amix=inputs=2:normalize=0[a]"]
            clarity["classic_would_be"] = speech_clarity(inputs, cf, timeline, work / f"clarity_c_{lang}", job["duration"])
        if clarity is not None and mix_mode == "stem_duck":  # what the old voice-over mix would have measured
            cin = ["-i", str(work / "orig.wav")] + inputs[2:-2]
            cf = [f"[0:a]volume={job.get('bg_volume', 0.85)}[bg]"] + [f for f in filt if "adelay" in f]
            cf += [f"{vmix}amix=inputs={len(clips)}:normalize=0,apad[vm]", "[vm]asplit=2[vk][vo]",
                   "[bg][vk]sidechaincompress=threshold=0.03:ratio=5:attack=15:release=350:makeup=1[bgd]",
                   "[bgd][vo]amix=inputs=2:normalize=0[a]"]
            clarity["classic_would_be"] = speech_clarity(cin, cf, timeline, work / f"clarity_c_{lang}", job["duration"])
        # 3) final video
        final = out_dir / f"{job['episode']}_{lang}.mp4"
        run(["ffmpeg", "-y", "-v", "error", "-i", video, "-i", mix, "-map", "0:v", "-map", "1:a",
             "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", final])
        srt = out_dir / f"{job['episode']}_{lang}.srt"
        write_srt(timeline, srt)
        if job.get("burn_subtitles", True):
            ass = work / f"{lang}.ass"
            band = job.get("sub_band") if job.get("blur_chinese_subs", True) else None  # [y, h] of the Chinese subtitle strip
            write_ass(timeline, ass, video, job.get("cards", []), lang, band,
                      above=job.get("sub_band") if not job.get("blur_chinese_subs", True) else None)
            vf = f"ass={ass}"
            if band:
                vf = (f"split[a][b];[b]crop=iw:{band[1]}:0:{band[0]},boxblur=lr=12:lp=3:cr=6:cp=3,eq=brightness=-0.08[bl];"
                      f"[a][bl]overlay=0:{band[0]},ass={ass}")
            run(["ffmpeg", "-y", "-v", "error", "-i", final, "-vf", vf,
                 "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "copy",
                 out_dir / f"{job['episode']}_{lang}_sub.mp4"])
        polish(out_dir / f"{job['episode']}_{lang}_sub.mp4" if job.get("burn_subtitles", True) else final,
               out_dir / f"{job['episode']}_{lang}_final.mp4", job.get("hook"))
        run(["ffmpeg", "-y", "-v", "error", "-i", mix, "-c:a", "libmp3lame", "-b:a", "160k",
             out_dir / f"{job['episode']}_{lang}_audio.mp3"])
        if job.get("team") and ai.has_gemini():
            rv = reviewer.review(out_dir / f"{job['episode']}_{lang}_final.mp4", lang, out_dir / f"review_{lang}.json",
                                 passes=int(job["team"].get("review_passes", 1) or 1), facts={"speech_clarity": clarity} if job["team"].get("review_facts") else None)
            used["audience_panel"] = rv.get("averages") or rv.get("error")
        report[lang] = {"windows": wins, "engine": eng, "voices_used": used, "skipped_lines": skipped,
                        "overruns": [{"line": i, "over_s": o} for i, (_, _, o) in enumerate(clips) if o > 0.3],
                        "genders": genders, "f0": {k: round(v) for k, v in f0s.items()},
                        "mix": mix_mode, "speech_clarity": clarity,
                        "naturalness_mos": mos if eng == "team" else None,
                        "voice_gain_db": gains or None}
    (out_dir / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
