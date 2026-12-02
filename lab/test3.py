"""Lab test 3: raw GitHub Models responses for debugging."""
import json, os, pathlib, requests
OUT = pathlib.Path("lab/out"); OUT.mkdir(parents=True, exist_ok=True)
tok = os.environ["GITHUB_TOKEN"]
res = {}
for name, h in {
    "gh_json": {"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "Content-Type": "application/json"},
    "plain": {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
}.items():
    out = {}
    for url, body in (("https://models.github.ai/catalog/models", None),
                      ("https://models.github.ai/inference/chat/completions", {"model": "openai/gpt-4.1-mini", "messages": [{"role": "user", "content": "Say hi in Vietnamese."}]}),
                      ("https://models.inference.ai.azure.com/chat/completions", {"model": "gpt-4o-mini", "messages": [{"role": "user", "content": "Say hi in Vietnamese."}]})):
        try:
            r = requests.post(url, headers=h, json=body, timeout=60) if body else requests.get(url, headers=h, timeout=60)
            out[url] = {"status": r.status_code, "ctype": r.headers.get("content-type"), "len": len(r.content), "text": r.text[:400]}
        except Exception as e:
            out[url] = repr(e)
    res[name] = out
json.dump(res, open(OUT / "models_debug.json", "w"), indent=1)
print(json.dumps(res, indent=1))
