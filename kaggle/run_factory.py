"""Run the dubbing factory on a free Kaggle notebook when GitHub Actions minutes are used up.

Paste this whole file into ONE code cell of a Kaggle notebook (Settings: Internet ON, accelerator None),
then "Save Version" -> "Save & Run All". It:
  1. reads the keys from Kaggle Secrets (never printed),
  2. clones only the needed parts of the private repo (the repo is ~8 GB, so a partial, sparse clone),
  3. builds the same Python 3.11 + CPU torch 2.6 environment as .github/workflows/dub.yml (in its own venv,
     so Kaggle's preinstalled numpy 2 / tensorflow cannot break Chatterbox or VieNeu),
  4. dubs every jobs/<name> that has no out/<name>/report.json and no "hold": true (or only JOB if set),
  5. commits out/<name> back to the same branch with [skip ci] so the blocked Actions workflow is not triggered.

Kaggle Secrets needed (Add-ons -> Secrets): GH_TOKEN (fine-grained token, this repo only, Contents: read and write),
GEMINI_API_KEY, GROQ_API_KEY, OPENROUTER_API_KEY, HF_TOKEN. Missing optional keys only switch off that team member.
"""
import json, os, pathlib, subprocess, sys

REPO = "tranngocduy17102006-dot/cinevandor-factory"
BRANCH = os.environ.get("BRANCH", "main")
JOB = os.environ.get("JOB", "")          # e.g. "jobs/sq1"; empty = every pending job
WORK = pathlib.Path("/tmp/factory")
VENV = pathlib.Path("/tmp/venv")


def secrets():
    keys = {}
    try:
        from kaggle_secrets import UserSecretsClient
        c = UserSecretsClient()
        for name in ["GH_TOKEN", "GEMINI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY", "HF_TOKEN", "ELEVENLABS_API_KEY"]:
            try:
                v = c.get_secret(name)
                if v:
                    keys[name] = v
            except Exception:
                pass
    except ImportError:
        keys = {k: os.environ[k] for k in ["GH_TOKEN", "GEMINI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY", "HF_TOKEN"] if os.environ.get(k)}
    print("keys found:", sorted(keys))   # names only, never values
    if "GH_TOKEN" not in keys:
        sys.exit("GH_TOKEN secret is missing: the notebook cannot read or save the repo")
    return keys


def run(cmd, cwd=None, env=None, hide=None, check=True):
    """Run a shell command; anything in `hide` is masked in the printed output."""
    p = subprocess.run(cmd, shell=True, cwd=cwd, env=env, text=True, capture_output=True)
    out = (p.stdout or "") + (p.stderr or "")
    for h in hide or []:
        out = out.replace(h, "***")
    print(out[-4000:])
    if check and p.returncode:
        raise RuntimeError(f"command failed ({p.returncode})")
    return p


def clone(tok):
    url = f"https://x-access-token:{tok}@github.com/{REPO}.git"
    if not WORK.exists():
        run(f"git clone --depth 1 --filter=blob:none --sparse --branch {BRANCH} {url} {WORK}", hide=[tok])
    run("git sparse-checkout set scripts docs .github", cwd=WORK)
    tracked = run("git ls-tree -r --name-only HEAD", cwd=WORK).stdout.split("\n")
    jobs = sorted({p.split("/")[1] for p in tracked if p.startswith("jobs/") and p.endswith("/job.json")})
    done = {p.split("/")[1] for p in tracked if p.startswith("out/") and p.endswith("/report.json")}
    pending = [JOB.strip("/").split("/")[-1]] if JOB else [j for j in jobs if j not in done]
    run("git sparse-checkout add " + " ".join(f"jobs/{j} out/{j}" for j in pending), cwd=WORK)
    keep = []
    for j in pending:
        jf = WORK / "jobs" / j / "job.json"
        if not jf.exists():
            continue
        if not JOB and json.loads(jf.read_text()).get("hold") is True:
            print("on hold:", j)
            continue
        keep.append(j)
    print("to dub:", keep)
    return keep


def install():
    py = VENV / "bin" / "python"
    if py.exists():
        return py
    run("apt-get update -qq && apt-get install -y -qq ffmpeg fonts-dejavu-core espeak-ng rubberband-cli", check=False)
    run(f"pip install -q uv && uv venv --python 3.11 {VENV}")
    pip = f"uv pip install --python {py} -q"
    cpu = "--index-url https://download.pytorch.org/whl/cpu"
    run(f"{pip} torch==2.6.0 torchaudio==2.6.0 {cpu}")
    run(f"{pip} demucs==4.0.1 soundfile requests edge-tts faster-whisper chatterbox-tts speechbrain scikit-learn "
        f"--extra-index-url https://download.pytorch.org/whl/cpu --index-strategy unsafe-best-match")
    if run(f"{pip} vieneu", check=False).returncode:
        run(f"{pip} vieneu --extra-index-url https://pnnbao97.github.io/llama-cpp-python-v0.3.16/cpu/ --index-strategy unsafe-best-match", check=False)
    keep = run(f"uv pip freeze --python {py}").stdout
    pins = [l for l in keep.split("\n") if l.lower().split("==")[0] in ("torch", "torchaudio", "numpy", "transformers", "librosa", "protobuf")]
    pathlib.Path("/tmp/keep.txt").write_text("\n".join(pins) + "\n")
    for extra in ['"audio-separator[cpu]"', "funasr", "git+https://github.com/sarulab-speech/UTMOSv2.git"]:
        if run(f"{pip} -c /tmp/keep.txt {extra} --extra-index-url https://download.pytorch.org/whl/cpu --index-strategy unsafe-best-match", check=False).returncode:
            print("optional tool not installed:", extra)
    run(f"{pip} --reinstall --no-deps torchvision==0.21.0 {cpu}", check=False)   # same CUDA-torchvision guard as dub.yml
    run(f'{py} -c "from transformers import LlamaModel; from chatterbox.tts import ChatterboxTTS; print(\'voice check: chatterbox OK\')"', check=False)
    return py


def save(tok, j):
    url = f"https://x-access-token:{tok}@github.com/{REPO}.git"
    run(f"git config user.name cinevandor-factory && git config user.email factory@users.noreply.github.com", cwd=WORK)
    run(f"{VENV}/bin/python scripts/pack_out.py out/{j}", cwd=WORK, check=False)
    run(f"git add --sparse out/{j}", cwd=WORK, check=False)
    if run(f'git commit -m "Dub results: jobs/{j} (Kaggle) [skip ci]"', cwd=WORK, check=False).returncode:
        return
    for _ in range(6):
        if run(f"git pull --rebase -q {url} {BRANCH} && git push -q {url} HEAD:{BRANCH}", cwd=WORK, hide=[tok], check=False).returncode == 0:
            print("saved:", j)
            return
    print("could not push results for", j, "- they stay in", WORK / "out" / j)


def main():
    keys = secrets()
    todo = clone(keys["GH_TOKEN"])
    if not todo:
        print("nothing to dub")
        return
    py = install()
    env = dict(os.environ, **{k: v for k, v in keys.items() if k != "GH_TOKEN"})
    env["PATH"] = f"{VENV}/bin:" + env["PATH"]
    for j in todo:
        print("=== dubbing", j)
        p = subprocess.run([str(py), "scripts/dub.py", f"jobs/{j}"], cwd=WORK, env=env)
        print(j, "finished with code", p.returncode)
        save(keys["GH_TOKEN"], j)


main()
