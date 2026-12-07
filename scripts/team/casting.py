"""Casting director: who speaks each line (speaker clustering), male/female, and a clean voice sample per character."""
import json, pathlib, subprocess
import numpy as np


def _cut(src, a, b, dst, sr=16000):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{max(a, 0):.2f}", "-to", f"{b:.2f}", "-i", str(src),
                    "-ac", "1", "-ar", str(sr), str(dst)], check=True)
    return dst


_INA = r"""
import sys, json
from inaSpeechSegmenter import Segmenter
seg = Segmenter(vad_engine="smn", detect_gender=True)
f = m = 0.0
for p in sys.argv[1:]:
    for lab, a, b in seg(p):
        if lab == "female":
            f += b - a
        elif lab == "male":
            m += b - a
print("INA_RESULT", json.dumps([f, m]))
"""


def ina_gender(wav_paths):
    """Share of female speech in these clips according to inaSpeechSegmenter (None if unavailable).
    Runs in a separate process: a TensorFlow/NumPy mismatch can crash the interpreter (segfault), which
    must not kill the whole dub - casting then falls back to pitch + coach votes."""
    try:
        r = subprocess.run(["python", "-c", _INA] + [str(p) for p in wav_paths],
                           capture_output=True, text=True, timeout=600)
        res = [l for l in r.stdout.splitlines() if l.startswith("INA_RESULT ")]
        if r.returncode != 0 or not res:
            raise RuntimeError(f"exit {r.returncode}: {(r.stderr or '').strip()[-300:]}")
        f, m = json.loads(res[-1].split(" ", 1)[1])
        return f / (f + m) if f + m > 0 else None
    except Exception as e:
        print("WARNING inaSpeechSegmenter unavailable:", e, flush=True)
        return None


def cast(vocals, lines, work, median_f0, threshold=0.7, min_ref=0.0):
    import torch, torchaudio
    from speechbrain.inference.speaker import EncoderClassifier
    from sklearn.cluster import AgglomerativeClustering
    work = pathlib.Path(work) / "cast"; work.mkdir(parents=True, exist_ok=True)
    enc = EncoderClassifier.from_hparams(source="speechbrain/spkrec-ecapa-voxceleb", savedir=str(work / "ecapa"))
    embs, idx, dur = {}, [], {}
    for i, ln in enumerate(lines):
        a, b = ln["start"], ln.get("zh_end", ln["start"] + 1.5)
        dur[i] = b - a
        if b - a < 0.6:
            continue
        f = _cut(vocals, a, b, work / f"l{i:03d}.wav")
        wav, sr = torchaudio.load(str(f))
        if wav.shape[1] < 8000:
            continue
        e = enc.encode_batch(wav).squeeze().numpy()
        embs[i] = e / (np.linalg.norm(e) + 1e-9); idx.append(i)
    if len(idx) < 2:
        return {}, {}
    E = np.stack([embs[i] for i in idx])
    lab = AgglomerativeClustering(n_clusters=None, distance_threshold=threshold, metric="cosine",
                                  linkage="average").fit_predict(E)
    spk = {i: int(c) for i, c in zip(idx, lab)}
    cents = {c: E[lab == c].mean(0) for c in set(lab)}
    if min_ref > 0:
        try:
            spk, cents = _merge_tiny(spk, cents, dur, work, median_f0, min_ref)
        except Exception as e:  # any problem: keep the original clusters
            print("WARNING tiny-speaker merge skipped:", e, flush=True)
    for i, ln in enumerate(lines):  # short lines: nearest character by time (neighbouring line) as a fallback
        if i not in spk:
            near = min(idx, key=lambda j: abs(lines[j]["start"] - ln["start"]))
            spk[i] = spk[near]
    speakers = {}
    for c in cents:
        mine = sorted([i for i in idx if spk[i] == c], key=lambda i: -dur[i])
        f0s = [median_f0(work / f"l{i:03d}.wav") for i in mine[:12]]
        f0s = [f for f in f0s if f > 0]
        f0 = float(np.median(f0s)) if f0s else 0.0
        ref_parts, total = [], 0.0
        for i in mine:
            ref_parts.append(work / f"l{i:03d}.wav"); total += dur[i]
            if total >= 6.0:
                break
        ref = work / f"spk{c}.wav"
        lst = work / f"spk{c}.txt"
        lst.write_text("".join(f"file '{p.resolve()}'\n" for p in ref_parts))
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-t", "8",
                        "-ac", "1", "-ar", "24000", str(ref)], check=True)
        fem = ina_gender([work / f"l{i:03d}.wav" for i in mine[:8]])
        speakers[c] = {"lines": len(mine), "ref_sec": round(min(total, 8.0), 2), "f0": round(f0), "female_share": None if fem is None else round(fem, 2),
                       "gender": "f" if f0 >= 190 else "m", "ref": str(ref)}
    return spk, speakers


def _merge_tiny(spk, cents, dur, work, median_f0, min_ref, max_dist=0.8, max_df0=45.0):
    """A 'character' heard for less than min_ref seconds gives the voice cloner a 0.5-1 s sample, which
    clones badly (VieNeu/Chatterbox want 3-8 s). Fold such a cluster into the most similar bigger
    character when the embeddings are close (cosine distance <= max_dist, just above the 0.7 clustering
    cut) and the pitch agrees (same voice register). Otherwise keep it as its own character."""
    def total(c):
        return sum(dur[i] for i in spk if spk[i] == c)
    def f0(c):
        v = [median_f0(work / f"l{i:03d}.wav") for i in spk if spk[i] == c]
        v = [x for x in v if x > 0]
        return float(np.median(v)) if v else 0.0
    changed = True
    while changed and len(cents) > 1:
        changed = False
        for c in sorted(cents, key=total):
            if total(c) >= min_ref:
                continue
            fc = f0(c)
            best, bd = None, 9.0
            for o in cents:
                if o == c or total(o) < min_ref:
                    continue
                d = 1.0 - float(np.dot(cents[c], cents[o]) / (np.linalg.norm(cents[c]) * np.linalg.norm(cents[o]) + 1e-9))
                fo = f0(o)
                if d < bd and (fc <= 0 or fo <= 0 or abs(fc - fo) <= max_df0):
                    best, bd = o, d
            if best is not None and bd <= max_dist:
                n_c, n_o = sum(1 for i in spk if spk[i] == c), sum(1 for i in spk if spk[i] == best)
                print(f"casting: merged tiny speaker {c} ({total(c):.1f}s, f0 {fc:.0f}) into {best} "
                      f"(cos dist {bd:.2f}, f0 {f0(best):.0f})", flush=True)
                for i in spk:
                    if spk[i] == c:
                        spk[i] = int(best)
                cents[best] = (cents[best] * n_o + cents[c] * n_c) / (n_o + n_c)
                del cents[c]
                changed = True
                break
    return spk, cents
