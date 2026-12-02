"""Lab test 5: which AI keys exist (under the right or misspelled names) and actually work. Never prints a key."""
import json, os, pathlib, requests
OUT = pathlib.Path("lab/out"); OUT.mkdir(parents=True, exist_ok=True)
checks = {
    "GEMINI": lambda k: requests.get("https://generativelanguage.googleapis.com/v1beta/models", headers={"x-goog-api-key": k}, timeout=30),
    "GROQ": lambda k: requests.get("https://api.groq.com/openai/v1/models", headers={"Authorization": f"Bearer {k}"}, timeout=30),
    "OPENROUTER": lambda k: requests.get("https://openrouter.ai/api/v1/key", headers={"Authorization": f"Bearer {k}"}, timeout=30),
    "HF": lambda k: requests.get("https://huggingface.co/api/whoami-v2", headers={"Authorization": f"Bearer {k}"}, timeout=30),
    "MISTRAL": lambda k: requests.get("https://api.mistral.ai/v1/models", headers={"Authorization": f"Bearer {k}"}, timeout=30),
    "CEREBRAS": lambda k: requests.get("https://api.cerebras.ai/v1/models", headers={"Authorization": f"Bearer {k}"}, timeout=30),
}
res = {}
for name, val in sorted(os.environ.items()):
    if not name.startswith("K_") or not val:
        continue
    svc = next((s for s in checks if s in name), None)
    try:
        r = checks[svc](val.strip())
        res[name[2:]] = {"service": svc, "works": r.ok, "status": r.status_code}
    except Exception as e:
        res[name[2:]] = {"service": svc, "works": False, "error": repr(e)[:120]}
json.dump(res, open(OUT / "keys.json", "w"), indent=1)
print(json.dumps(res, indent=1))
