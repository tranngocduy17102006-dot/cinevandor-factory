"""Lab test 7: is there a ChatGPT/OpenAI key in the secrets (under any likely name), and does it have API credit? Never prints a key."""
import json, os, pathlib, requests
OUT = pathlib.Path("lab/out"); OUT.mkdir(parents=True, exist_ok=True)
res = {}
for name, val in sorted(os.environ.items()):
    if not name.startswith("K_") or not val:
        continue
    k = val.strip(); h = {"Authorization": f"Bearer {k}"}
    m = requests.get("https://api.openai.com/v1/models", headers=h, timeout=30)
    r = {"models_status": m.status_code}
    if m.ok:
        ids = [x["id"] for x in m.json().get("data", [])]
        r["image_models"] = [i for i in ids if "image" in i or "dall" in i]
        c = requests.post("https://api.openai.com/v1/chat/completions", headers=h, timeout=60,
                          json={"model": "gpt-4o-mini", "messages": [{"role": "user", "content": "hi"}], "max_tokens": 1})
        r["chat_status"] = c.status_code
        if not c.ok:
            r["chat_error"] = c.json().get("error", {}).get("code") if c.headers.get("content-type", "").startswith("application/json") else c.text[:100]
    else:
        try:
            r["error"] = m.json().get("error", {}).get("code")
        except Exception:
            r["error"] = m.text[:100]
    res[name[2:]] = r
res["_checked_names"] = len([n for n in os.environ if n.startswith("K_")])
json.dump(res, open(OUT / "openai.json", "w"), indent=1)
print(json.dumps(res, indent=1))
