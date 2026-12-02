"""Lab test 2: which free LLMs GitHub Models gives this repo, and how well they localize + review."""
import json, os, pathlib, requests
OUT = pathlib.Path("lab/out"); OUT.mkdir(parents=True, exist_ok=True)
h = {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Content-Type": "application/json", "Accept": "application/vnd.github+json"}
res = {}
c = requests.get("https://models.github.ai/catalog/models", headers=h, timeout=60)
res["catalog_status"] = c.status_code
try:
    res["catalog"] = [(m.get("id"), m.get("rate_limit_tier")) for m in c.json()]
except Exception:
    res["catalog"] = c.text[:500]
L = json.load(open("jobs/ds1p1/job.json"))["lines"][:12]
style = open("docs/translation_style.md").read()
src = "\n".join(f"{i}|{l['en']}" for i, l in enumerate(L))
ask = ("Localize these anime dub lines into natural, funny Northern Vietnamese for YouTube. "
       "Return ONLY a JSON list of objects {\"i\":int,\"vi\":str,\"emotion\":one of calm,happy,angry,sad,afraid,surprised,shout,whisper}.\n" + src)
res["answers"] = {}
for m in ["openai/gpt-4.1", "openai/gpt-4.1-mini", "openai/gpt-4o-mini", "deepseek/DeepSeek-V3-0324", "meta/Llama-3.3-70B-Instruct", "xai/grok-3-mini", "mistral-ai/mistral-medium-2505"]:
    body = {"model": m, "messages": [{"role": "system", "content": style}, {"role": "user", "content": ask}], "temperature": 0.8}
    try:
        r = requests.post("https://models.github.ai/inference/chat/completions", headers=h, json=body, timeout=180)
        res["answers"][m] = r.json()["choices"][0]["message"]["content"] if r.ok else f"{r.status_code} {r.text[:300]}"
    except Exception as e:
        res["answers"][m] = repr(e)
json.dump(res, open(OUT / "models.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False)[:2000])
