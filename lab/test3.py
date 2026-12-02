"""Lab test 3b: which outside AI endpoints the runner can reach."""
import json, pathlib, requests, socket
OUT = pathlib.Path("lab/out"); OUT.mkdir(parents=True, exist_ok=True)
res = {}
for url in ["https://models.github.ai/inference/chat/completions", "https://api.github.com/zen",
            "https://generativelanguage.googleapis.com/v1beta/models", "https://api.groq.com/openai/v1/models",
            "https://openrouter.ai/api/v1/models", "https://api.mistral.ai/v1/models", "https://huggingface.co/api/models?limit=1",
            "https://api.cerebras.ai/v1/models", "https://example.com"]:
    host = url.split("/")[2]
    try:
        ip = socket.gethostbyname(host)
    except Exception as e:
        ip = repr(e)
    try:
        r = requests.get(url, timeout=30)
        res[url] = {"ip": ip, "status": r.status_code, "ctype": r.headers.get("content-type"), "text": r.text[:150]}
    except Exception as e:
        res[url] = {"ip": ip, "error": repr(e)[:200]}
json.dump(res, open(OUT / "reach.json", "w"), indent=1)
print(json.dumps(res, indent=1))
