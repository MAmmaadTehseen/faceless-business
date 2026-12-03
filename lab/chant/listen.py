"""Sound check: an AI listens to each foreign word. Warn-only until it proves reliable on single words."""
import difflib, io, json, os, unicodedata, uuid, urllib.request
import numpy as np, soundfile as sf
MODEL = "whisper-large-v3"


def norm(s):
    return "".join(c for c in unicodedata.normalize("NFKC", s).lower() if c.isalnum() or unicodedata.category(c).startswith("M"))


def hear(wav: bytes, lang: str) -> str:
    b = uuid.uuid4().hex
    body = b"".join(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in
                    (("model", MODEL), ("language", lang), ("response_format", "json")))
    body += f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="w.wav"\r\nContent-Type: audio/wav\r\n\r\n'.encode() + wav + f"\r\n--{b}--\r\n".encode()
    base = (os.environ.get("LUNAROUTE_BASE_URL") or "https://gw.lunaroute.com").rstrip("/")
    q = urllib.request.Request(base + "/v1/audio/transcriptions", body, {"authorization": "Bearer " + os.environ["LUNAROUTE_API_KEY"],
                               "content-type": f"multipart/form-data; boundary={b}", "user-agent": "shorts-lab"})
    return json.load(urllib.request.urlopen(q, timeout=90)).get("text", "")


def listen(data, out):
    stats = json.loads((out / "audio_stats.json").read_text()); a, sr = sf.read(out / "voice_stem.wav", dtype="float32"); res = []
    for p in stats["words"]:
        if p["kind"] not in ("native", "echo"):
            continue
        lg = data["languages"][p["li"]]
        s = int((p["beat_s"] - 0.04) * sr); seg = a[max(0, s):int((p["beat_s"] + p["dur"]) * sr)]
        pad = np.zeros(int(0.5 * sr), np.float32); buf = io.BytesIO(); sf.write(buf, np.concatenate([pad, seg, pad]), sr, format="WAV")
        try:
            t = hear(buf.getvalue(), lg["code"]); sc = max(difflib.SequenceMatcher(None, norm(t), norm(x)).ratio() for x in (lg["native"], lg["tts_text"]))
            res.append({"lang": lg["code"], "voice": p["voice"], "expected": lg["native"], "heard": t, "match": round(sc, 2)})
        except Exception as e:
            res.append({"lang": lg["code"], "voice": p["voice"], "error": f"{type(e).__name__}: {str(e)[:120]}"})
    return res
