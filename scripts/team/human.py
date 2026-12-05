"""Human voice actor: the user's own phone recordings -> one clean, character-styled clip per script line.

The user reads the script in order, pausing between lines, re-reading a line after a mistake.
We clean the audio, cut it on pauses, transcribe each piece (faster-whisper, Vietnamese),
match pieces to script lines in order (the last take of a line wins), and give each character
a light voice treatment so one person can play the whole cast.
"""
import difflib, json, re, subprocess, unicodedata, pathlib

# mild per-character treatments (pitch in semitones, extra ffmpeg filters)
ROLE_FX = {
    "SƯ PHỤ": (-2.5, "aecho=0.7:0.6:30:0.12"),
    "HỆ THỐNG": (1.5, "highpass=f=250,flanger=delay=2:depth=1.5:speed=0.6,aecho=0.8:0.7:12:0.25"),
    "QUỶ": (-4.0, "aecho=0.8:0.7:60|120:0.35|0.2,lowpass=f=6000"),
    "MA VƯƠNG": (-5.5, "aecho=0.8:0.8:80|160:0.4|0.25"),
    "BÌNH LUẬN": (2.0, "highpass=f=180,lowpass=f=7000"),
    "XUNG": (1.0, ""),
    "DẪN TRUYỆN": (-0.5, ""),
    "ĐẠO SĨ": (0.0, ""),
}


def _run(cmd):
    subprocess.run([str(c) for c in cmd], check=True)


def _norm(t):
    t = unicodedata.normalize("NFC", t.lower())
    return re.sub(r"[^\w ]", " ", t).split()


def _sim(a, b):
    a, b = _norm(a), _norm(b)
    if not a or not b:
        return 0.0
    return difflib.SequenceMatcher(None, a, b).ratio()


def _silences(wav, db=-38, d=0.45):
    p = subprocess.run(["ffmpeg", "-i", str(wav), "-af", f"silencedetect=n={db}dB:d={d}", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", p)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", p)]
    return list(zip(starts, ends + [None] * (len(starts) - len(ends))))


def _dur(wav):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(wav)],
                                capture_output=True, text=True).stdout or 0)


def prepare(job_dir, lines, work, has_rubberband=True):
    """Returns {line_index: wav_path}. Recordings: job_dir/voice/*.(m4a|mp3|wav|aac|caf), sorted by name."""
    job_dir, work = pathlib.Path(job_dir), pathlib.Path(work)
    recs = sorted([p for p in (job_dir / "voice").glob("*") if p.suffix.lower() in (".m4a", ".mp3", ".wav", ".aac", ".caf", ".ogg", ".mp4")])
    if not recs:
        raise FileNotFoundError("no recordings in voice/")
    hw = work / "human"; hw.mkdir(parents=True, exist_ok=True)
    from faster_whisper import WhisperModel
    model = WhisperModel("small", device="cpu", compute_type="int8")
    pieces = []  # (wav, text) in reading order
    for r_i, rec in enumerate(recs):
        clean = hw / f"rec{r_i}.wav"
        _run(["ffmpeg", "-y", "-v", "error", "-i", rec, "-ac", "1", "-ar", "48000", "-af",
              "highpass=f=80,afftdn=nf=-25,loudnorm=I=-18:TP=-2", clean])
        total = _dur(clean)
        cuts, prev = [], 0.0
        for s, e in _silences(clean):
            if s - prev > 0.25:
                cuts.append((max(prev - 0.08, 0), s + 0.08))
            prev = e if e is not None else total
        if total - prev > 0.25:
            cuts.append((max(prev - 0.08, 0), total))
        for k, (a, b) in enumerate(cuts):
            pw = hw / f"r{r_i}_{k:04d}.wav"
            _run(["ffmpeg", "-y", "-v", "error", "-ss", f"{a:.3f}", "-to", f"{b:.3f}", "-i", clean, pw])
            segs, _ = model.transcribe(str(pw), language="vi", beam_size=1, vad_filter=False)
            text = " ".join(s.text for s in segs).strip()
            pieces.append((pw, text))
    print(f"human: {len(pieces)} recorded pieces for {len(lines)} lines", flush=True)

    # monotonic matching: for each line, look ahead a few pieces (also pairs of pieces = a line read with a pause)
    out, p = {}, 0
    for i, ln in enumerate(lines):
        text = ln.get("vi", "")
        best = (0.0, None, None)
        for j in range(p, min(p + 8, len(pieces))):
            for span in (1, 2):
                if j + span > len(pieces):
                    continue
                cand = " ".join(pieces[x][1] for x in range(j, j + span))
                s = _sim(cand, text)
                # prefer later takes of the same line (a re-read after a mistake) when nearly as good
                if s >= best[0] - 0.05 and s >= 0.45:
                    nxt = _sim(pieces[j][1], lines[i + 1]["vi"]) if i + 1 < len(lines) else 0
                    if nxt < s:
                        best = (s, j, span)
        if best[1] is None:
            print(f"human: no take found for line {i}: {text[:40]}", flush=True)
            continue
        j, span = best[1], best[2]
        dst = hw / f"line_{i:03d}.wav"
        if span == 1:
            _run(["ffmpeg", "-y", "-v", "error", "-i", pieces[j][0], dst])
        else:
            lst = hw / f"cat_{i}.txt"
            lst.write_text("".join(f"file '{pieces[x][0].resolve()}'\n" for x in range(j, j + span)))
            _run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, dst])
        semis, fx = ROLE_FX.get(ln.get("role", ""), (0.0, ""))
        if semis or fx:
            styled = hw / f"line_{i:03d}_fx.wav"
            chain = []
            if semis:
                chain.append(f"rubberband=pitch={2 ** (semis / 12):.4f}:formant=shifted" if has_rubberband
                             else f"asetrate=48000*{2 ** (semis / 12):.4f},aresample=48000,atempo={1 / 2 ** (semis / 12):.4f}")
            if fx:
                chain.append(fx)
            _run(["ffmpeg", "-y", "-v", "error", "-i", dst, "-af", ",".join(chain), styled])
            dst = styled
        out[i] = dst
        p = j + span
    (work / "human_match.json").write_text(json.dumps({str(k): str(v) for k, v in out.items()}, ensure_ascii=False))
    print(f"human: matched {len(out)}/{len(lines)} lines", flush=True)
    return out
