"""lab/myvoice/clone.py: several versions of the channel owner's OWN voice (his recording, his consent), English and
Hindi-Urdu, for a listening test. Free models, CPU, nothing is posted.

The recording never enters the repository (it is public): the workflow copies it from the private store and sends
the takes back there. No workflow artifacts hold audio.

  clone.py matrix                      -> the job list for the workflow (variants.json, "only" narrows it)
  clone.py source <variant id>         -> a stock voice speaks the script line by line into /tmp/src (for "vc")
  clone.py make <variant id> --ref wav -> out/mv/<id>.wav + .json (line times, settings)
  clone.py check <variant id>          -> what a recogniser hears per line, error rate, pace, mp3

Engines (licences: Chatterbox code + weights MIT, Kokoro Apache 2.0, Veena Apache 2.0, SNAC MIT, faster-whisper MIT):
  cb    Chatterbox English, speaks the text in the reference voice
  mtl   Chatterbox Multilingual (23 languages), same idea, language en or hi
  cbhi  Chatterbox Multilingual Hindi finetune (the demo Space's loader, as lab/hindi/bench.py)
  vc    Chatterbox voice conversion: a stock voice acts the line, the reference voice replaces its sound
"""
import json
import subprocess
import sys
import time
import unicodedata
import re
from pathlib import Path

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
OUT = HERE.parent.parent / "out/mv"
SRC = Path("/tmp/src")
SR = 24000
GAP = 0.22


def conf():
    return json.loads((HERE / "variants.json").read_text())


def variant(vid):
    return next(v for v in conf()["variants"] if v["id"] == vid)


def lines(v):
    """The script of a variant: "script" names one of the real posted Shorts, else the test script of its language."""
    return json.loads((HERE / "scripts.json").read_text())[v.get("script") or v["lang"]]


def trim(a, pad=0.04):
    a = np.asarray(a, np.float32).reshape(-1)
    loud = np.nonzero(np.abs(a) > 0.02 * max(1e-6, np.abs(a).max()))[0]
    if not len(loud):
        return a
    return a[max(0, loud[0] - int(pad * SR)):loud[-1] + int(pad * SR)]


def to_sr(a, sr):
    a = np.asarray(a, np.float32).reshape(-1)
    return a if sr == SR else np.interp(np.arange(0, len(a), sr / SR), np.arange(len(a)), a).astype(np.float32)


def cpu_torch():
    """Checkpoints saved on a GPU must open on a CPU runner."""
    import torch
    real = torch.load

    def load(*a, **k):
        if k.get("map_location") is None:
            k["map_location"] = "cpu"
        return real(*a, **k)
    torch.load = load
    torch.set_num_threads(4)
    return torch


def cut_ref(ref, v):
    """15 s of the recording, mono, levelled"""
    s, e = v.get("cut") or conf()["ref_cuts"][v["ref"]]
    out = "/tmp/ref-cut.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", str(s), "-to", str(e), "-i", ref, "-ac", "1", "-ar", "24000",
                    "-af", "highpass=f=70,loudnorm=I=-20:TP=-2", out], check=True)
    return out


# ---- engines: each yields one float array (24 kHz) per script line ----

MODELS = {}


def model(name, load):
    if name not in MODELS:
        MODELS[name] = load()
    return MODELS[name]


def cb(v, ref):
    torch = cpu_torch()
    from chatterbox.tts import ChatterboxTTS
    m = model("cb", lambda: ChatterboxTTS.from_pretrained("cpu"))
    m.prepare_conditionals(ref, exaggeration=v["exag"])
    for i, ln in enumerate(lines(v)):
        torch.manual_seed(7 + i)
        w = m.generate(ln["text"], exaggeration=min(1.0, v["exag"] + (0.1 if i == 0 else 0)), cfg_weight=v["cfg"])
        yield to_sr(w.squeeze().detach().cpu().numpy(), m.sr)


def mtl(v, ref):
    torch = cpu_torch()
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    m = model("mtl", lambda: ChatterboxMultilingualTTS.from_pretrained("cpu"))
    for i, ln in enumerate(lines(v)):
        torch.manual_seed(7 + i)
        w = m.generate(ln["text"], language_id=v["lang"], audio_prompt_path=ref if i == 0 else None,
                       exaggeration=min(1.0, v["exag"] + (0.1 if i == 0 else 0)), cfg_weight=v["cfg"])
        yield to_sr(w.squeeze().detach().cpu().numpy(), m.sr)


def cbhi(v, ref):
    torch = cpu_torch()
    sys.path.insert(0, "/tmp/cbhi")
    from chatterbox.src.chatterbox.tts import ChatterboxTTS
    m = model("cbhi", lambda: ChatterboxTTS.from_pretrained("cpu"))
    m.prepare_conditionals(ref, exaggeration=v["exag"])
    for i, ln in enumerate(lines(v)):
        torch.manual_seed(7 + i)
        w = m.generate(ln["text"], exaggeration=min(1.0, v["exag"] + (0.1 if i == 0 else 0)), temperature=0.8,
                       cfg_weight=v["cfg"], language_id="hi")
        yield to_sr(w.squeeze(0).detach().cpu().numpy(), m.sr)


def vc(v, ref):
    cpu_torch()
    from chatterbox.vc import ChatterboxVC
    m = model("vc", lambda: ChatterboxVC.from_pretrained("cpu"))
    for ln in lines(v):
        w = m.generate(str(SRC / v["script"] / f"{ln['id']}.wav"), target_voice_path=ref)
        yield to_sr(w.squeeze().detach().cpu().numpy(), m.sr)


# ---- stock voices that act the lines for "vc" ----

def source(v):
    for one in each(v):
        source_one(one)


def source_one(v):
    (SRC / v["script"]).mkdir(parents=True, exist_ok=True)
    if v["source"] == "kokoro":
        from kokoro import KPipeline
        pipe = KPipeline(lang_code="h" if v["lang"] == "hi" else "a", repo_id="hexgrad/Kokoro-82M")
        takes = (np.concatenate([np.asarray(r.audio) for r in pipe(ln["text"], voice=v["source_voice"], speed=1.0)])
                 for ln in lines(v))
    else:   # veena: the generator in lab/hindi/bench.py, with this script
        sys.path.insert(0, str(HERE.parent / "hindi"))
        import bench
        bench.lines = lambda: lines(v)
        takes = bench.veena(v["source_voice"], None)
    for ln, a in zip(lines(v), takes):
        sf.write(SRC / v["script"] / f"{ln['id']}.wav", trim(a), SR)
        print("source", ln["id"], flush=True)


def faster(a, tempo):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-af",
                          f"atempo={tempo:.4f}", "-f", "f32le", "-"], input=a.astype(np.float32).tobytes(),
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def each(v):
    """A variant with "scripts" speaks each of them: one take per script, named <id>-<script>."""
    if not v.get("scripts"):
        return [v]
    return [{**v, "id": f"{v['id']}-{sc}", "script": sc} for sc in v["scripts"]]


def tighten(a, most=0.32):
    """Pauses inside a line longer than `most` seconds lose their middle."""
    h = SR // 100
    n = len(a) // h
    if n < 10:
        return a
    r = np.sqrt((a[:n * h].reshape(n, h) ** 2).mean(1))
    quiet = r < 0.05 * np.percentile(r, 95)
    keep, run, lim = np.ones(n, bool), 0, int(most * 100)
    for i in range(n + 1):
        if i < n and quiet[i]:
            run += 1
            continue
        if run > lim:
            keep[i - run + lim // 2:i - lim // 2 - lim % 2] = False
        run = 0
    return np.concatenate([a[:n * h].reshape(n, h)[keep].reshape(-1), a[n * h:]])


def make(v, ref):
    ref = cut_ref(ref, v)
    for one in each(v):
        make_one(one, ref)


def make_one(v, ref):
    OUT.mkdir(parents=True, exist_ok=True)
    t0, takes = time.time(), []
    for ln, a in zip(lines(v), {"cb": cb, "mtl": mtl, "cbhi": cbhi, "vc": vc}[v["engine"]](v, ref)):
        takes.append(trim(a))
        print(v["id"], ln["id"], round(len(takes[-1]) / SR, 1), "s", flush=True)
    words = sum(len(ln["text"].split()) for ln in lines(v))
    tempo = 1.0
    if v.get("pace"):   # Shorts pace: long pauses shortened, then one tempo for the whole take (same pitch)
        takes = [tighten(a) for a in takes]
    if v.get("wpm"):
        speech = sum(len(a) for a in takes) / SR
        want = words * 60 / v["wpm"] - GAP * (len(takes) - 1)
        lo = 0.9 if v.get("pace") else 1.0
        tempo = min(1.35 if v.get("pace") else 1.25, max(lo, speech / want))
        takes = [faster(a, tempo) for a in takes] if abs(tempo - 1) > 0.01 else takes
    parts, times, t = [], [], 0.0
    for ln, a in zip(lines(v), takes):
        times.append({"id": ln["id"], "text": ln["text"], "start": round(t, 3), "end": round(t + len(a) / SR, 3)})
        parts += [a, np.zeros(int(GAP * SR), np.float32)]
        t += len(a) / SR + GAP
    full = np.concatenate(parts[:-1])
    full = full / max(1e-6, np.abs(full).max()) * 0.89
    sf.write(OUT / f"{v['id']}.wav", full, SR)
    (OUT / f"{v['id']}.json").write_text(json.dumps({**v, "seconds": round(len(full) / SR, 2), "tempo": round(tempo, 3),
                                                    "wpm": round(words / (len(full) / SR) * 60),
                                                    "made_in_s": round(time.time() - t0), "lines": times},
                                                   ensure_ascii=False, indent=1))
    print(v["id"], round(len(full) / SR, 1), "s, made in", round(time.time() - t0), "s")


def norm(s, lang):
    if lang == "hi":
        s = unicodedata.normalize("NFD", s)
        s = "".join(c for c in s if c != "\u093c")
        s = unicodedata.normalize("NFC", s).replace("ँ", "ं")
        return re.sub(r"[^\u0900-\u097F]", "", s)
    return re.sub(r"[^a-z0-9]", "", s.lower())


def cer(a, b):
    p = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        q = [i]
        for j, y in enumerate(b, 1):
            q.append(min(p[j] + 1, q[-1] + 1, p[j - 1] + (x != y)))
        p = q
    return p[-1] / max(1, len(a))


def check(v):
    """Line by line (a whole take in one pass makes the recogniser skip the middle)."""
    from faster_whisper import WhisperModel
    model = WhisperModel("large-v3-turbo", device="cpu", compute_type="int8")
    wav = OUT / f"{v['id']}.wav"
    meta = json.loads(wav.with_suffix(".json").read_text())
    a, sr = sf.read(wav, dtype="float32")
    for ln in meta["lines"]:
        cut = a[max(0, int((ln["start"] - 0.1) * sr)):int((ln["end"] + 0.15) * sr)]
        cut16 = np.interp(np.arange(0, len(cut), sr / 16000), np.arange(len(cut)), cut).astype(np.float32)
        segs, _ = model.transcribe(cut16, language=v["lang"], beam_size=5, vad_filter=False, condition_on_previous_text=False)
        ln["heard"] = " ".join(s.text.strip() for s in segs)
        ln["cer"] = round(cer(norm(ln["text"], v["lang"]), norm(ln["heard"], v["lang"])), 3)
    h = sr // 100
    r = np.sqrt((a[:len(a) // h * h].reshape(-1, h) ** 2).mean(1))
    run = longest = 0
    for q in r < 0.05 * np.percentile(r, 95):
        run = run + 1 if q else 0
        longest = max(longest, run)
    want, heard = " ".join(x["text"] for x in meta["lines"]), " ".join(x["heard"] for x in meta["lines"])
    worst = max(meta["lines"], key=lambda x: x["cer"])
    meta.update(cer=round(cer(norm(want, v["lang"]), norm(heard, v["lang"])), 3), worst_line=worst["id"],
                worst_cer=worst["cer"], longest_pause_s=longest / 100)
    wav.with_suffix(".json").write_text(json.dumps(meta, ensure_ascii=False, indent=1))
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(wav), "-b:a", "160k", str(wav.with_suffix(".mp3"))], check=True)
    print(v["id"], "error rate", meta["cer"], "| worst line", worst["id"], worst["cer"], "| pace", meta["wpm"],
          "| longest pause", meta["longest_pause_s"], flush=True)


def main():
    cmd = sys.argv[1]
    if cmd == "matrix":
        c = conf()
        print(json.dumps({"include": [{"id": v["id"], "engine": v["engine"], "source": v.get("source", ""),
                                       "ref_file": v.get("ref_file", "voice_ref.wav")}
                                      for v in c["variants"] if not c["only"] or v["id"] in c["only"]]}))
        return
    v = variant(sys.argv[2])
    if cmd == "source":
        source(v)
    elif cmd == "make":
        make(v, sys.argv[sys.argv.index("--ref") + 1])
    elif cmd == "check":
        for one in each(v):
            check(one)


if __name__ == "__main__":
    main()
