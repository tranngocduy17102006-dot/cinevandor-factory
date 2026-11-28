"""R&D (optional, not used by dub.py): listen to the Chinese audio by itself.

Demucs vocals -> faster-whisper (MIT) Chinese transcript with timestamps
-> sherpa-onnx (Apache-2.0) speaker diarization -> draft job lines.
If the job already has hand-made lines, also scores how close the machine got.

Usage: python scripts/asr.py <job_dir> <out_dir>
"""
import json, os, subprocess, sys, time, pathlib, collections
import numpy as np, soundfile as sf


def run(cmd):
    print("+", " ".join(map(str, cmd)), flush=True)
    subprocess.run(cmd, check=True)


def transcribe(wav, model_name):
    from faster_whisper import WhisperModel
    t = time.time()
    m = WhisperModel(model_name, device="cpu", compute_type="int8", cpu_threads=4)
    lang = os.environ.get("ASR_LANG", "zh") or None  # "" = auto-detect (EP1 mixes Chinese + Japanese)
    vad = {"threshold": float(os.environ.get("ASR_VAD", "0.5")), "min_silence_duration_ms": 400}
    segs, info = m.transcribe(str(wav), language=lang, vad_filter=True, vad_parameters=vad, word_timestamps=True,
                              multilingual=lang is None,
                              initial_prompt="以下是普通话的句子。" if lang == "zh" else None, condition_on_previous_text=False)
    out = [{"start": round(s.start, 2), "end": round(s.end, 2), "zh": s.text.strip()} for s in segs]
    return out, round(time.time() - t, 1)


def diarize(wav16, seg_model, emb_model, threshold, n=-1):
    import sherpa_onnx as so
    cfg = so.OfflineSpeakerDiarizationConfig(
        segmentation=so.OfflineSpeakerSegmentationModelConfig(
            pyannote=so.OfflineSpeakerSegmentationPyannoteModelConfig(model=seg_model)),
        embedding=so.SpeakerEmbeddingExtractorConfig(model=emb_model),
        clustering=so.FastClusteringConfig(num_clusters=n, threshold=threshold),
        min_duration_on=0.3, min_duration_off=0.5)
    sd = so.OfflineSpeakerDiarization(cfg)
    x, sr = sf.read(str(wav16), dtype="float32")
    assert sr == sd.sample_rate, (sr, sd.sample_rate)
    t = time.time()
    res = sd.process(x).sort_by_start_time()
    return [{"start": round(r.start, 2), "end": round(r.end, 2), "spk": int(r.speaker)} for r in res], round(time.time() - t, 1)


def spk_at(diar, a, b):
    ov = collections.Counter()
    for d in diar:
        o = min(b, d["end"]) - max(a, d["start"])
        if o > 0:
            ov[d["spk"]] += o
    return ov.most_common(1)[0][0] if ov else -1


def score(lines, asr, diar):
    """Match each hand-made line to the nearest ASR segment start; measure speaker purity."""
    offs, matched, pairs = [], [], []
    for i, ln in enumerate(lines):
        s = float(ln["start"])
        nxt = float(lines[i + 1]["start"]) if i + 1 < len(lines) else s + 3
        cand = [a for a in asr if s - 1.0 <= a["start"] <= min(s + 1.5, nxt + 0.5)]
        a = min(cand, key=lambda a: abs(a["start"] - s)) if cand else None
        if a:
            offs.append(a["start"] - s)
            win = (a["start"], a["end"])
        else:
            win = (s, min(s + 1.5, nxt))
        matched.append({"i": i, "start": s, "asr_start": a and a["start"], "asr_end": a and a["end"],
                        "zh": a and a["zh"], "speaker": ln["speaker"]})
        if diar is not None:
            pairs.append((ln["speaker"], spk_at(diar, *win)))
    r = {"lines": len(lines), "matched": sum(m["asr_start"] is not None for m in matched),
         "median_offset_s": round(float(np.median(offs)), 2) if offs else None,
         "mean_abs_offset_s": round(float(np.mean(np.abs(offs))), 2) if offs else None}
    if pairs:
        by_c = collections.defaultdict(collections.Counter)
        for g, c in pairs:
            by_c[c][g] += 1
        r["clusters"] = len([c for c in by_c if c >= 0])
        r["purity"] = round(sum(cnt.most_common(1)[0][1] for cnt in by_c.values()) / len(pairs), 2)
        r["cluster_map"] = {str(c): dict(cnt) for c, cnt in by_c.items()}
    return r, matched


def main(job_dir, out_dir):
    job_dir, out_dir = pathlib.Path(job_dir), pathlib.Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    work = pathlib.Path("/tmp/asr"); work.mkdir(exist_ok=True)
    job = json.loads((job_dir / "job.json").read_text())
    run(["ffmpeg", "-v", "error", "-y", "-i", job_dir / job.get("video", "video.mp4"), "-vn", "-ac", "2", "-ar", "44100", work / "orig.wav"])
    t = time.time()
    run([sys.executable, "-m", "demucs", "--two-stems=vocals", "-n", "htdemucs", "-o", work / "sep", work / "orig.wav"])
    t_demucs = round(time.time() - t, 1)
    voc = work / "sep" / "htdemucs" / "orig" / "vocals.wav"
    run(["ffmpeg", "-v", "error", "-y", "-i", voc, "-ac", "1", "-ar", "16000", work / "voc16.wav"])

    report = {"demucs_s": t_demucs, "asr": {}, "diar": {}}
    asr_best = None
    for name in sys.argv[3:] or ["large-v3-turbo"]:
        try:
            asr, sec = transcribe(work / "voc16.wav", name)
        except Exception as e:
            report["asr"][name] = {"error": repr(e)[:300]}; continue
        (out_dir / f"transcript_{name}.json").write_text(json.dumps(asr, ensure_ascii=False, indent=1))
        sc, _ = score(job.get("lines", []), asr, None)
        report["asr"][name] = {"seconds": sec, "segments": len(asr), **sc}
        asr_best = asr_best or (name, asr)

    seg = "models/sherpa-onnx-pyannote-segmentation-3-0/model.onnx"
    emb = "models/3dspeaker_speech_eres2net_base_sv_zh-cn_3dspeaker_16k.onnx"
    n_spk = len({l["speaker"] for l in job.get("lines", [])})
    best = None
    for th, n in [(0.5, -1), (0.6, -1), (0.7, -1), (0.8, -1), (0.9, -1), (0.0, n_spk)]:
        key = f"n={n}" if n > 0 else f"th={th}"
        try:
            diar, sec = diarize(work / "voc16.wav", seg, emb, th or 0.5, n)
        except Exception as e:
            report["diar"][key] = {"error": repr(e)[:300]}; continue
        sc, matched = score(job.get("lines", []), asr_best[1] if asr_best else [], diar)
        report["diar"][key] = {"seconds": sec, "turns": len(diar), "clusters": sc.get("clusters"),
                               "purity": sc.get("purity"), "cluster_map": sc.get("cluster_map")}
        if best is None or (sc.get("purity", 0), -abs(sc.get("clusters", 99) - n_spk)) > best[0]:
            best = ((sc.get("purity", 0), -abs(sc.get("clusters", 99) - n_spk)), key, diar, matched)

    if asr_best and best:
        _, key, diar, matched = best
        draft = [{"start": a["start"], "zh_end": a["end"], "speaker": f"spk{spk_at(diar, a['start'], a['end'])}",
                  "zh": a["zh"], "en": "", "vi": ""} for a in asr_best[1]]
        (out_dir / "draft_job_lines.json").write_text(json.dumps(draft, ensure_ascii=False, indent=1))
        (out_dir / "matched_vs_handmade.json").write_text(json.dumps(matched, ensure_ascii=False, indent=1))
        report["best_diar"] = key
    (out_dir / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
