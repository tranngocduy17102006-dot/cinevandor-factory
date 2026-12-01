"""CineVandor dub factory: one job folder -> dubbed EN + VI videos.

Steps: extract audio -> Demucs removes the original voices (keeps music/SFX)
-> ElevenLabs TTS per line with a fixed voice per character -> fit each line
into its time slot -> mix over the background -> mux with the video.
"""
import json, os, subprocess, sys, time, pathlib, requests

API = "https://api.elevenlabs.io/v1"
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


def write_ass(timeline, path, video):
    """Subtitles sit where the partner's burned-in Chinese subtitles were (bottom band)."""
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height", "-of", "csv=p=0:s=x", str(video)],
                         capture_output=True, text=True, check=True).stdout.strip()
    w, h = map(int, out.split("x"))
    size, mv = round(h * 0.06), round(h * 0.075)
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,DejaVu Sans,{size},&H00FFFFFF,&H000000FF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,{max(2, round(size*0.09))},1,2,{round(w*0.06)},{round(w*0.06)},{mv},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    for i, (a, b, text) in enumerate(timeline):
        nxt = timeline[i + 1][0] if i + 1 < len(timeline) else b + 1
        end = min(b + 0.25, nxt - 0.02) if nxt > a else b
        t = text.replace("{", "(").replace("}", ")")
        ev.append(f"Dialogue: 0,{ts_ass(a)},{ts_ass(end)},Default,,0,0,0,,{t}")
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


def zonos_tts(text, ref, dest, lang_code):
    """ZONOS3-Mini (Zyphra, Apache-2.0 weights) via its local C++/ggml CPU server (127.0.0.1:1919):
    zero-shot clone of the original voice."""
    import base64
    url = os.environ.get("ZONOS_URL", "http://127.0.0.1:1919")
    body = {"text": text, "language": lang_code, "stream": False, "format": "wav", "speaker_mode": "embedding",
            "speaker_audio_base64": base64.b64encode(pathlib.Path(ref).read_bytes()).decode()}
    r = requests.post(url + "/v2/generate", json=body, timeout=600)
    if r.status_code != 200 and lang_code == "vi":
        for alt in ("vi_vn", "vie"):
            body["language"] = alt
            r = requests.post(url + "/v2/generate", json=body, timeout=600)
            if r.status_code == 200:
                print("zonos: vietnamese code =", alt, flush=True)
                break
    if r.status_code != 200:
        raise RuntimeError(f"zonos {r.status_code}: {r.text[:500]}")
    pathlib.Path(dest).write_bytes(r.content)
    tmp = pathlib.Path(str(dest) + ".t.wav")
    run(["ffmpeg", "-y", "-v", "error", "-i", str(dest), "-af",
         "silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse",
         str(tmp)])
    tmp.replace(dest)


def valid_audio(path):
    try:
        return duration(path) > 0.2
    except Exception:
        return False


def zonos_batch(job, lines, lang, line_refs, char_refs, work):
    """Generate every line in parallel (server batches requests); bad/empty output -> retry once -> Edge fallback."""
    from concurrent.futures import ThreadPoolExecutor
    code = job.get("zonos_lang", {"en": "en_us", "vi": "vi"})[lang]

    def one(i):
        ln = lines[i]
        lref, ldur = line_refs[i]
        ref = lref if ldur >= 3.0 else char_refs[ln["speaker"]]
        raw = work / f"{lang}_{i:03d}_zn.wav"
        t0 = time.time()
        for attempt in range(2):
            try:
                zonos_tts(ln[lang], ref, raw, code)
                if valid_audio(raw):
                    print(f"zonos {lang} line {i}: {time.time()-t0:.1f}s ({duration(raw):.2f}s audio)", flush=True)
                    return raw, "zonos3(clone of original line)" if ref == lref else "zonos3(clone of character)"
                print(f"zonos {lang} line {i}: invalid audio, attempt {attempt}", flush=True)
            except Exception as e:
                print(f"zonos {lang} line {i}: error {e}", flush=True)
        fb = work / f"{lang}_{i:03d}_fb.mp3"
        got = edge_tts(ln[lang], job["edge_voices"][lang][ln["speaker"]], fb)
        return (fb, f"{got} (fallback)") if got else (None, None)

    t0 = time.time()
    with ThreadPoolExecutor(job.get("zonos_workers", 4)) as ex:
        res = dict(zip(range(len(lines)), ex.map(one, range(len(lines)))))
    print(f"zonos {lang}: {len(lines)} lines in {time.time()-t0:.0f}s", flush=True)
    return res


def keep_non_dialogue(vocals, job, dst):
    """Original laughs/shouts/breaths outside the dialogue windows are kept."""
    wins = "+".join(f"between(t,{max(l['start']-0.15,0):.2f},{l.get('zh_end', l['start']+2)+0.25:.2f})"
                    for l in job["lines"])
    run(["ffmpeg", "-y", "-v", "error", "-i", str(vocals), "-af", f"volume=0:enable='{wins}'", str(dst)])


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
    run([sys.executable, "-m", "demucs", "--two-stems=vocals", "-n", "htdemucs", "-o", work / "sep", work / "orig.wav"])
    bg = work / "sep" / "htdemucs" / "orig" / "no_vocals.wav"
    vocals = work / "sep" / "htdemucs" / "orig" / "vocals.wav"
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
    if any(e.startswith("chatterbox") or "+vc" in e or e == "zonos" for e in engines.values()):
        line_refs, char_refs = build_refs(job, vocals, work)

    lines = job["lines"]
    engine = job.get("engine", "elevenlabs")
    print("engine:", engine, flush=True)
    report = {}
    for lang in job.get("langs", ["en", "vi"]):
        eng = engines.get(lang, engine)
        zpre = zonos_batch(job, lines, lang, line_refs, char_refs, work) if eng == "zonos" else {}
        voices = job["edge_voices" if eng.startswith("edge") else "voices"][lang] if eng not in ("chatterbox", "zonos") else {}
        clips, used, prev_end, skipped, timeline = [], {}, 0.0, [], []
        for i, ln in enumerate(lines):
            raw = work / f"{lang}_{i:03d}.mp3"
            if eng == "chatterbox":
                lref, ldur = line_refs[i]
                ref = lref if ldur >= 2.5 else char_refs[ln["speaker"]]
                raw = raw.with_name(raw.stem + "_tts.wav")
                chatterbox_tts(ln[lang], ref, raw, job.get("exaggeration", 0.6))
                used[ln["speaker"]] = "chatterbox(clone of original line)" if ref == lref else "chatterbox(clone of character)"
            elif eng == "zonos":
                raw, how = zpre[i]
                if raw is None:
                    skipped.append(i)
                    continue
                used[ln["speaker"]] = how
            elif eng.startswith("edge"):
                got = edge_tts(ln[lang], voices[ln["speaker"]], raw)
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
                    chatterbox_vc(raw, lref, conv)
                    raw = conv
                    used[ln["speaker"]] = got + " -> vc(original line voice)"
                elif eng.endswith("+vc"):
                    conv = raw.with_name(raw.stem + "_vc.wav")
                    chatterbox_vc(raw, char_refs[ln["speaker"]], conv)
                    raw = conv
                    used[ln["speaker"]] = got + " -> vc(original voice)"
            else:
                used[ln["speaker"]] = tts(ln[lang], voices[ln["speaker"]], job["model_id"], lang,
                                          raw, job["fallback_voice"])
            nxt = lines[i + 1]["start"] if i + 1 < len(lines) else job["duration"]
            d = duration(raw)
            if wins:
                on, off = wins[i]
                nxt_on = wins[i + 1][0] if i + 1 < len(lines) else job["duration"]
                start = max(on, prev_end + 0.03)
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
            filt = f"atempo={speed:.3f}" if speed >= 0.5 else "atempo=0.5"
            run(["ffmpeg", "-y", "-v", "error", "-i", raw, "-af", filt, "-ar", "44100", "-ac", "2", fit])
            prev_end = start + d / speed
            clips.append((start, fit, round(prev_end - (wins[i][1] if wins else nxt), 2)))
            timeline.append((start, prev_end, ln[lang]))
        # 2) mix voices over background
        inputs, filt = ["-i", str(bg)], ["[0:a]volume=0.85[bg]"]
        for k, (st, f, _) in enumerate(clips, start=1):
            inputs += ["-i", str(f)]
            ms = int(st * 1000)
            filt.append(f"[{k}:a]adelay={ms}|{ms}[v{k}]")
        mixin = "[bg]" + "".join(f"[v{k}]" for k in range(1, len(clips) + 1))
        filt.append(f"{mixin}amix=inputs={len(clips)+1}:normalize=0:duration=first,loudnorm=I=-14:TP=-1.5:LRA=11[a]")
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
        run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", ";".join(filt), "-map", "[a]", mix])
        # 3) final video
        final = out_dir / f"{job['episode']}_{lang}.mp4"
        run(["ffmpeg", "-y", "-v", "error", "-i", video, "-i", mix, "-map", "0:v", "-map", "1:a",
             "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", final])
        srt = out_dir / f"{job['episode']}_{lang}.srt"
        write_srt(timeline, srt)
        if job.get("burn_subtitles", True):
            ass = work / f"{lang}.ass"
            write_ass(timeline, ass, video)
            run(["ffmpeg", "-y", "-v", "error", "-i", final, "-vf", f"ass={ass}",
                 "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "copy",
                 out_dir / f"{job['episode']}_{lang}_sub.mp4"])
        polish(out_dir / f"{job['episode']}_{lang}_sub.mp4" if job.get("burn_subtitles", True) else final,
               out_dir / f"{job['episode']}_{lang}_final.mp4", job.get("hook"))
        run(["ffmpeg", "-y", "-v", "error", "-i", mix, "-c:a", "libmp3lame", "-b:a", "160k",
             out_dir / f"{job['episode']}_{lang}_audio.mp3"])
        report[lang] = {"windows": wins, "engine": eng, "voices_used": used, "skipped_lines": skipped,
                        "overruns": [{"line": i, "over_s": o} for i, (_, _, o) in enumerate(clips) if o > 0.3]}
    (out_dir / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
