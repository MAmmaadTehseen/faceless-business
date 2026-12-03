"""Usage: .venv/bin/python lab/look.py "question" img1 [img2 ...]  -> glm-5.3-vision answer."""
import base64, io, json, os, re, sys, urllib.request
from PIL import Image
key = os.environ.get("ANTHROPIC_API_KEY", "")
blocks = []
for p in sys.argv[2:]:
    im = Image.open(p).convert("RGB"); im.thumbnail((1600, 1600)); b = io.BytesIO(); im.save(b, "JPEG", quality=88)
    blocks.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": base64.b64encode(b.getvalue()).decode()}})
blocks.append({"type": "text", "text": sys.argv[1]})
req = urllib.request.Request("https://gw.lunaroute.com/v1/messages", json.dumps({"model": "glm-5.3-vision", "max_tokens": 4000, "messages": [{"role": "user", "content": blocks}]}).encode(),
    {"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json", "user-agent": "python-client"})
r = json.load(urllib.request.urlopen(req, timeout=180)); t = "".join(c.get("text", "") for c in r["content"])
if not t.strip(): sys.exit("EMPTY ANSWER, retry: " + str(r)[:400])
print(re.sub(r".*</think>", "", t, flags=re.S).strip() or t)
