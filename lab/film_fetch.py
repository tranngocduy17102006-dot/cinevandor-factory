"""Download the film's scene images (signed ElevenLabs links, valid ~2h) into lab/in/film/."""
import os, requests
os.makedirs("lab/in/film", exist_ok=True)
U = {
 "s00_anchor": "https://elevenlabsusercontent.com/database/workspace/c5b9cce6041c419086a202e6ba26a1dc/content_generation/8k9MGOtRvJseHckk8FU9/BCfrAD0S4s9QhY1Vs0pJ/content.png?response-content-disposition=attachment%3B%20filename%3D%22ElevenLabs_image_google-nano-banana-2_A%20wide%20horizont_2026-12-03T19%3A37%3A42.png%22%3B%20filename%2A%3DUTF-8%27%27ElevenLabs_image_google-nano-banana-2_A%2520wide%2520horizont_2026-12-03T19%253A37%253A42.png&Expires=1796335200&KeyName=assets-cdn-key-1&Signature=abxYL5V1E_2Oq_gq91M7V60pVMU=",
 "s01_wake": "https://elevenlabsusercontent.com/database/workspace/c5b9cce6041c419086a202e6ba26a1dc/content_generation/Rzi9GWr8GSMfDDgws3EZ/XKdWyEy5Au5sYvsq0Gvx/content.png?response-content-disposition=attachment%3B%20filename%3D%22ElevenLabs_image_google-nano-banana-2_Using%20the%20attac_2026-12-03T19%3A37%3A55.png%22%3B%20filename%2A%3DUTF-8%27%27ElevenLabs_image_google-nano-banana-2_Using%2520the%2520attac_2026-12-03T19%253A37%253A55.png&Expires=1796335200&KeyName=assets-cdn-key-1&Signature=pWPKEcVWiX4DRken_zicQ9Q58jM=",
 "s02_mocked": "https://elevenlabsusercontent.com/database/workspace/c5b9cce6041c419086a202e6ba26a1dc/content_generation/AtlehoMKR87i5GupUHUQ/dOc8KymQlIMY4RVQV7ne/content.png?response-content-disposition=attachment%3B%20filename%3D%22ElevenLabs_image_google-nano-banana-2_Using%20the%20attac_2026-12-03T19%3A38%3A03.png%22%3B%20filename%2A%3DUTF-8%27%27ElevenLabs_image_google-nano-banana-2_Using%2520the%2520attac_2026-12-03T19%253A38%253A03.png&Expires=1796335200&KeyName=assets-cdn-key-1&Signature=X9-WdlkZ-B5OjyWkACFnFm35S_U=",
}
for k, u in U.items():
    r = requests.get(u, timeout=120); print(k, r.status_code, len(r.content))
    if r.ok: open(f"lab/in/film/{k}.png", "wb").write(r.content)
