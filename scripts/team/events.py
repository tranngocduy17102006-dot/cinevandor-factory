"""Sound-event listener: SenseVoice (FunASR) finds laughter/crying/applause in the original voice track, so real
laughs can be kept without keeping any Chinese words."""
import subprocess


def find_laughs(vocals, lines, work, min_len=0.4):
    try:
        from funasr import AutoModel
    except Exception as e:
        print("WARNING funasr not installed:", e, flush=True)
        return []
    model = AutoModel(model="FunAudioLLM/SenseVoiceSmall", hub="hf", disable_update=True, device="cpu")
    spans, busy = [], [(l["start"] - 0.15, l.get("zh_end", l["start"] + 1.5) + 0.25) for l in lines]
    # check 1-second windows outside dialogue
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(vocals)],
                               capture_output=True, text=True).stdout or 0)
    t = 0.0
    while t < dur:
        if not any(a < t + 1.0 and t < b for a, b in busy):
            clip = f"{work}/ev.wav"
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-t", "1.0", "-i", str(vocals), "-ac", "1", "-ar", "16000", clip], check=True)
            try:
                txt = model.generate(input=clip, language="auto", use_itn=False)[0]["text"]
            except Exception:
                txt = ""
            if "<|Laughter|>" in txt or "<|Cry|>" in txt:
                words = txt.split("|>")[-1].strip()
                if len(words) <= 1:  # an event with no words in it
                    if spans and t - spans[-1][1] < 0.05:
                        spans[-1][1] = t + 1.0
                    else:
                        spans.append([t, t + 1.0])
        t += 1.0
    return [s for s in spans if s[1] - s[0] >= min_len]


def laugh_track(vocals, spans, dst):
    """Original voice track muted everywhere except the laugh/cry spans."""
    if not spans:
        return None
    expr = "+".join(f"between(t,{a:.2f},{b:.2f})" for a, b in spans)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(vocals), "-af", f"volume='if({expr},1,0)':eval=frame", str(dst)], check=True)
    return dst
