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

    lines = job["lines"]
    engine = job.get("engine", "elevenlabs")
    print("engine:", engine, flush=True)
    report = {}
    for lang in ("en", "vi"):
        voices = job["edge_voices" if engine == "edge" else "voices"][lang]
        clips, used, prev_end, skipped = [], {}, 0.0, []
        for i, ln in enumerate(lines):
            raw = work / f"{lang}_{i:03d}.mp3"
            if engine == "edge":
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
        run(["ffmpeg", "-y", "-v", "error", "-i", mix, "-c:a", "libmp3lame", "-b:a", "160k",
             out_dir / f"{job['episode']}_{lang}_audio.mp3"])
        report[lang] = {"engine": engine, "voices_used": used, "skipped_lines": skipped,
                        "overruns": [{"line": i, "over_s": o} for i, (_, _, o) in enumerate(clips) if o > 0.3]}
    (out_dir / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
