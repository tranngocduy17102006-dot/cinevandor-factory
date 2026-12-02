"""Sound engineer: removes the original voices. BS-RoFormer (python-audio-separator, MIT) is much cleaner
than Demucs on dialogue; Demucs stays as the fallback."""
import pathlib, shutil, subprocess, sys

MODEL = "model_bs_roformer_ep_317_sdr_12.9755.ckpt"


def separate(orig_wav, work):
    out = pathlib.Path(work) / "roformer"; out.mkdir(parents=True, exist_ok=True)
    try:
        from audio_separator.separator import Separator
        sep = Separator(output_dir=str(out), output_format="WAV")
        sep.load_model(model_filename=MODEL)
        files = [out / f if not pathlib.Path(f).is_absolute() else pathlib.Path(f) for f in sep.separate(str(orig_wav))]
        voc = next(f for f in files if "(Vocals)" in f.name)
        inst = next(f for f in files if "(Instrumental)" in f.name)
        return inst, voc, "bs-roformer"
    except Exception as e:
        print("WARNING roformer failed, using demucs:", e, flush=True)
        subprocess.run([sys.executable, "-m", "demucs", "--two-stems=vocals", "-n", "htdemucs", "-o", str(pathlib.Path(work) / "sep"),
                        str(orig_wav)], check=True)
        base = pathlib.Path(work) / "sep" / "htdemucs" / pathlib.Path(orig_wav).stem
        return base / "no_vocals.wav", base / "vocals.wav", "demucs"
