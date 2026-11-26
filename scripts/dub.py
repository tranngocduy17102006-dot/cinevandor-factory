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


_CB = {}


def make_refs(job, vocals, work, min_len=0.0):
    """One reference clip per character, cut from that character's ORIGINAL lines
    in the Demucs vocals stem (so the clone sounds like the source voice)."""
    lines, refs, segs = job["lines"], {}, {}
    for i, ln in enumerate(lines):
        nxt = lines[i + 1]["start"] if i + 1 < len(lines) else job["duration"]
        segs.setdefault(ln["speaker"], []).append((ln["start"], min(nxt, ln["start"] + 4.0)))
    for spk, parts in segs.items():
        picked, total = [], 0.0
        for a, b in parts:
            if total >= 12: break
            picked.append((a, b)); total += b - a
        sel = "+".join(f"between(t,{a:.2f},{b:.2f})" for a, b in picked)
        ref = work / f"ref_{spk}.wav"
        run(["ffmpeg", "-y", "-v", "error", "-i", vocals, "-af",
             f"aselect='{sel}',asetpts=N/SR/TB,silenceremove=stop_periods=-1:stop_duration=0.4:stop_threshold=-40dB,"
             "highpass=f=80,loudnorm=I=-20", "-ac", "1", "-ar", "24000", ref])
        if min_len and duration(ref) < min_len:  # Turbo wants >5 s: loop short refs
            looped = work / f"ref_{spk}_loop.wav"
            run(["ffmpeg", "-y", "-v", "error", "-stream_loop", "4", "-i", ref, "-t", "8", looped])
            ref = looped
        refs[spk] = ref
        print(f"ref {spk}: {total:.1f}s from {len(picked)} lines", flush=True)
    return refs


def chatterbox_tts(text, ref, dest, exaggeration=0.5, cfg=0.4, turbo=False):
    """Chatterbox (MIT, Resemble AI): zero-shot clone of `ref` + emotion knob, CPU.
    turbo=True uses Chatterbox-Turbo (350M, faster; no exaggeration knob)."""
    import torch, torchaudio as ta
    key = "turbo" if turbo else "m"
    if key not in _CB:
        torch.set_num_threads(os.cpu_count() or 4)
        if turbo:
            from chatterbox.tts_turbo import ChatterboxTurboTTS
            _CB[key] = ChatterboxTurboTTS.from_pretrained(device="cpu")
        else:
            from chatterbox.tts import ChatterboxTTS
            _CB[key] = ChatterboxTTS.from_pretrained(device="cpu")
    m = _CB[key]
    torch.manual_seed(7)
    t0 = time.time()
    if turbo:
        wav = m.generate(text, audio_prompt_path=str(ref))
    else:
        wav = m.generate(text, audio_prompt_path=str(ref), exaggeration=exaggeration, cfg_weight=cfg)
    wav_path = pathlib.Path(dest).with_suffix(".cb.wav")
    ta.save(str(wav_path), wav, m.sr)
    run(["ffmpeg", "-y", "-v", "error", "-i", wav_path, "-af",
         "silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse",
         "-b:a", "192k", dest])
    print(f"chatterbox {time.time()-t0:.1f}s exag={exaggeration}: {text}", flush=True)
    return f"{key}|clone:{ref.name}" + ("" if turbo else f"|exag={exaggeration}")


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

    lines = job["lines"]
    engines = job.get("engine", "elevenlabs")
    if isinstance(engines, str):
        engines = {"en": engines, "vi": engines}
    print("engine:", engines, flush=True)
    cb = {"chatterbox", "chatterbox-turbo"}
    refs = make_refs(job, vocals, work, 6.0 if "chatterbox-turbo" in engines.values() else 0.0) \
        if cb & set(engines.values()) else {}
    report = {}
    for lang in ("en", "vi"):
        engine = engines[lang]
        voices = job["edge_voices" if engine == "edge" else "voices"][lang] if engine not in cb else {}
        t_lang = time.time()
        clips, used, prev_end, skipped, timeline = [], {}, 0.0, [], []
        for i, ln in enumerate(lines):
            raw = work / f"{lang}_{i:03d}.mp3"
            if engine in cb:
                ex = ln.get("emotion", 0.75 if "!" in ln[lang] else 0.5)
                used[ln["speaker"]] = chatterbox_tts(ln[lang], refs[ln["speaker"]], raw, exaggeration=ex,
                                                     turbo=engine == "chatterbox-turbo")
            elif engine == "edge":
                got = edge_tts(ln[lang], voices[ln["speaker"]], raw)
                if got is None:
                    skipped.append(i)
                    continue
                used[ln["speaker"]] = got
            else:
                used[ln["speaker"]] = tts(ln[lang], voices[ln["speaker"]], job["model_id"], lang,
                                          raw, job["fallback_voice"])
            nxt = lines[i + 1]["start"] if i + 1 < len(lines) else job["duration"]
            start = max(ln["start"], prev_end + 0.05)
            slot = max(nxt - start - 0.08, 0.8)
            d = duration(raw)
            speed = min(max(d / slot, 1.0), 1.2)
            fit = work / f"{lang}_{i:03d}.wav"
            run(["ffmpeg", "-y", "-v", "error", "-i", raw, "-af", f"atempo={speed:.3f}",
                 "-ar", "44100", "-ac", "2", fit])
            prev_end = start + d / speed
            clips.append((start, fit, round(prev_end - nxt, 2)))
            timeline.append((start, prev_end, ln[lang]))
        # 2) mix voices over background
        inputs, filt = ["-i", str(bg)], ["[0:a]volume=0.85[bg]"]
        for k, (st, f, _) in enumerate(clips, start=1):
            inputs += ["-i", str(f)]
            ms = int(st * 1000)
            filt.append(f"[{k}:a]adelay={ms}|{ms}[v{k}]")
        mixin = "[bg]" + "".join(f"[v{k}]" for k in range(1, len(clips) + 1))
        filt.append(f"{mixin}amix=inputs={len(clips)+1}:normalize=0:duration=first,loudnorm=I=-14:TP=-1.5:LRA=11[a]")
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
        run(["ffmpeg", "-y", "-v", "error", "-i", mix, "-c:a", "libmp3lame", "-b:a", "160k",
             out_dir / f"{job['episode']}_{lang}_audio.mp3"])
        report[lang] = {"engine": engine, "tts_seconds": round(time.time() - t_lang), "voices_used": used, "skipped_lines": skipped,
                        "overruns": [{"line": i, "over_s": o} for i, (_, _, o) in enumerate(clips) if o > 0.3]}
    (out_dir / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
