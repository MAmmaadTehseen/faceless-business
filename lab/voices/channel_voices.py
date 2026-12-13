"""lab/voices/channel_voices.py: one designed narrator per explain channel (2026-12-13).

YouTube's inauthentic-content rule needs the channels to stay distinct, so every explain channel gets its own voice
instead of the shared lux-storyteller. Same free tools as voice round 4: Qwen3-TTS 1.7B VoiceDesign (Apache 2.0)
speaks a reference from a text description only (no real person is copied), LuxTTS (Apache 2.0) clones it.

  design  python lab/voices/channel_voices.py design --channel X --out out/cv     (qwen-tts env)
          -> out/cv/X/cand<seed>.wav + .txt: one reference per seed, one call each so the voice stays one voice
  sample  python lab/voices/channel_voices.py sample --channel X --out out/cv     (faster-whisper env + /tmp/luxenv)
          -> the same hook text through the production path (lab/voices/luxvoice.build_voice: spoken numbers,
             trim, breath squeeze, faster-whisper small.en caption timings), mastered to -14 LUFS, then checked:
             WER with an independent faster-whisper medium.en pass, caption timing drift against that pass,
             measured loudness, longest pause, clipping
  score   python lab/voices/channel_voices.py score --out out/cv                  (utmos/librosa/speechbrain env)
          -> UTMOSv2 naturalness, pitch range (flat = robotic), ECAPA speaker similarity between channels,
             automatic pick per channel (checks pass, most natural, unlike the other channels) -> out/cv/picks/
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
CFG = json.loads((HERE / "design.json").read_text())


def _trim(a: np.ndarray, sr: int, thr: float = 0.02) -> np.ndarray:
    win = int(0.01 * sr)
    n = max(1, len(a) // win)
    rms = np.sqrt((a[: n * win].reshape(n, win) ** 2).mean(axis=1))
    loud = np.nonzero(rms > thr * (rms.max() or 1))[0]
    if not len(loud):
        return a
    return a[max(0, loud[0] * win - int(0.05 * sr)): min(len(a), (loud[-1] + 1) * win + int(0.15 * sr))]


def _cut(a: np.ndarray, sr: int, most: float) -> np.ndarray:
    """LuxTTS reads only the first 5 s of a reference (encode_prompt duration=5) and transcribes them with whisper-tiny:
    a word cut in half there skews its speaking-rate estimate (run 49078739976: 250-350 wpm, slurred words). So the
    reference ends at the last pause (>= 70 ms quiet) before `most` seconds, with whole words only."""
    if len(a) / sr <= most:
        return a
    win = int(0.01 * sr)
    n = len(a) // win
    rms = np.sqrt((a[: n * win].reshape(n, win) ** 2).mean(axis=1))
    quiet = rms < 0.04 * (rms.max() or 1)
    best, run = None, 0
    for i in range(n):
        run = run + 1 if quiet[i] else 0
        if run >= 7 and 2.5 <= (i - run + 1) * 0.01 <= most - 0.08:
            best = i - run + 1
    end = (best * win + int(0.06 * sr)) if best else int(most * sr)
    out = a[:end].copy()
    k = int(0.03 * sr)
    out[-k:] *= np.linspace(1, 0, k, dtype=np.float32)
    return out


def design(ch: str, out: Path) -> None:
    import soundfile as sf
    import torch
    from qwen_tts import Qwen3TTSModel
    c = CFG["channels"][ch]
    m = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign", device_map="cpu", dtype=torch.float32)
    from faster_whisper import WhisperModel
    asr = WhisperModel("medium.en", device="cpu", compute_type="int8")
    d = out / ch
    d.mkdir(parents=True, exist_ok=True)
    for seed in CFG["seeds"]:
        torch.manual_seed(seed)
        np.random.seed(seed)
        wavs, sr = m.generate_voice_design(text=[c["ref_text"]], language=["English"], instruct=[c["design"]])
        a = _trim(np.asarray(wavs[0], np.float32).reshape(-1), sr)
        sf.write(d / f"cand{seed}.full.wav", a, sr)
        a = _cut(a, sr, CFG.get("ref_max_s", 4.9))
        sf.write(d / f"cand{seed}.wav", a, sr)
        # the exact words inside the cut reference (LuxTTS needs the prompt transcript; whisper-tiny guesses badly)
        import scipy.signal as ss
        segs, _ = asr.transcribe(ss.resample_poly(a, 2, 3).astype(np.float32) if sr == 24000 else a, beam_size=5, language="en")
        heard = " ".join(x.text.strip() for x in segs).strip()
        (d / f"cand{seed}.txt").write_text(heard)
        print(ch, seed, f"{len(a) / sr:.1f}s", repr(heard), flush=True)


def _toks(text: str) -> list[str]:
    sys.path.insert(0, str(HERE))
    from luxvoice import spoken
    t = spoken(text.replace("-", " ")).lower().replace("-", " ")
    return re.findall(r"[a-z0-9']+", t)


def _wer(ref: list[str], hyp: list[str]) -> tuple[float, list[str]]:
    sm = difflib.SequenceMatcher(None, ref, hyp, autojunk=False)
    errs, wrong = 0, []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            continue
        errs += max(i2 - i1, j2 - j1)
        wrong.append(f"{' '.join(ref[i1:i2]) or '(none)'} -> {' '.join(hyp[j1:j2]) or '(missing)'}")
    return round(errs / max(1, len(ref)), 3), wrong


def _lufs(path: Path) -> float:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    return float(m[-1]) if m else float("nan")


def master(src: Path, dst_wav: Path, dst_mp3: Path) -> None:
    """Two-pass loudnorm to -14 LUFS / -1.5 dBTP (linear when possible), 48 kHz."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(src), "-af",
                        "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"], capture_output=True, text=True)
    st = json.loads(r.stderr[r.stderr.rindex("{"): r.stderr.rindex("}") + 1])
    af = ("loudnorm=I=-14:TP=-1.5:LRA=11:linear=true:measured_I={input_i}:measured_TP={input_tp}:measured_LRA={input_lra}:"
          "measured_thresh={input_thresh}:offset={target_offset}").format(**st)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-af", af, "-ar", "48000", str(dst_wav)], check=True)
    for _ in range(3):   # linear loudnorm undershoots when the true-peak cap bites: fix the rest with gain + limiter
        got = _lufs(dst_wav)
        if abs(got + 14) <= 0.3:
            break
        tmp = dst_wav.with_suffix(".tmp.wav")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(dst_wav), "-af",
                        f"volume={-14 - got:.2f}dB,alimiter=limit=0.84:level=false", "-ar", "48000", str(tmp)], check=True)
        tmp.replace(dst_wav)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(dst_wav), "-b:a", "192k", str(dst_mp3)], check=True)


def sample(ch: str, out: Path) -> None:
    import soundfile as sf
    import scipy.signal as ss
    from faster_whisper import WhisperModel
    sys.path.insert(0, str(HERE))
    import luxvoice
    hook = CFG["hook"]
    sents = [s for s in re.split(r"(?<=[.?!])\s+", hook) if s.strip()]
    paragraphs = [{"id": f"p{i}", "text": s} for i, s in enumerate(sents)]
    d = out / ch
    refs = sorted(p for p in d.glob("cand*.wav") if p.stem.count(".") == 0) if ch != "storyteller" else [HERE.parent / "assets/voices/storyteller.wav"]
    d.mkdir(parents=True, exist_ok=True)
    asr = WhisperModel("medium.en", device="cpu", compute_type="int8")
    for ref in refs:
        name = ref.stem if ch != "storyteller" else "storyteller"
        row = {"channel": ch, "cand": name, "ref": str(ref)}
        target = CFG["channels"].get(ch, {}).get("wpm", 175)
        factor = 1.0
        try:
            for _ in range(3):   # pace: LuxTTS copies the reference's rate x1.3; refit the speed factor to the channel's wpm
                ps = [{**p, "speed": factor} for p in paragraphs]
                rt = ref.with_suffix(".txt").read_text().strip() if ch != "storyteller" else ""
                audio, timings = luxvoice.build_voice(ps, "lux", ref=ref, ref_text=rt)
                ws = [w for p in timings for w in p["words"]]
                speech = sum(p["end"] - p["start"] for p in timings)
                wpm = len(ws) / speech * 60 if speech else target
                print(ch, name, f"speed {factor}: {wpm:.0f} wpm (target {target})", flush=True)
                if abs(wpm / target - 1) <= 0.07:
                    break
                factor = round(min(1.2, max(0.6, factor * target / wpm)), 3)
            row["speed"] = factor
            row["lux_prompt_heard"] = luxvoice.LAST.get("lux_stdout", "")[-300:]
        except Exception as e:   # noqa: BLE001 - record and go on to the next candidate
            row["error"] = str(e)[-600:]
            (d / f"{name}.check.json").write_text(json.dumps(row, indent=1))
            print(json.dumps(row), flush=True)
            continue
        raw = d / f"{name}.raw.wav"
        sf.write(raw, audio, luxvoice.TTS_RATE)
        (d / f"{name}.timings.json").write_text(json.dumps(timings, indent=1))
        wav, mp3 = d / f"{name}.sample.wav", d / f"{name}.sample.mp3"
        master(raw, wav, mp3)
        y, sr = sf.read(wav, dtype="float32")
        y16 = ss.resample_poly(y, 1, 3).astype(np.float32)
        segs, _ = asr.transcribe(y16, word_timestamps=True, beam_size=5, language="en")
        hw = [w for s in segs for w in (s.words or [])]
        transcript = " ".join(w.word.strip() for w in hw)
        err, wrong = _wer(_toks(hook), _toks(transcript))
        # caption timing drift: our caption word starts (small.en) vs the independent medium.en pass
        cap = [w for p in timings for w in p["words"]]
        a = [re.sub(r"[^a-z0-9]", "", w["text"].lower()) for w in cap]
        b = [re.sub(r"[^a-z0-9]", "", w.word.lower()) for w in hw]
        diffs = []
        for blk in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
            for j in range(blk.size):
                diffs.append(abs(cap[blk.a + j]["start"] - float(hw[blk.b + j].start)))
        diffs = np.array(diffs) if diffs else np.array([9.0])
        gaps = [float(q.start - p.end) for p, q in zip(hw, hw[1:])]
        speech = float(hw[-1].end - hw[0].start) if hw else 0.0
        row.update({
            "seconds": round(len(y) / sr, 2),
            "lufs": round(_lufs(wav), 2),
            "peak": round(float(np.abs(y).max()), 3),
            "wer": err, "wrong": wrong, "transcript": transcript,
            "caption_words": len(cap), "timing_matched": int(len(diffs)) if diffs[0] != 9.0 else 0,
            "timing_median_s": round(float(np.median(diffs)), 3), "timing_p90_s": round(float(np.percentile(diffs, 90)), 3),
            "timing_max_s": round(float(diffs.max()), 3),
            "wpm": round(len(hw) / speech * 60, 1) if speech else 0,
            "longest_pause_s": round(max(gaps, default=0.0), 2),
            "first_word_ok": bool(b and b[0] in ("here", "heres")), "last_word_ok": bool(b and b[-1] == "again"),
            "model": luxvoice.LAST.get("model"),
        })
        (d / f"{name}.check.json").write_text(json.dumps(row, indent=1))
        print(json.dumps({k: v for k, v in row.items() if k != "transcript"}), flush=True)


def passes(r: dict) -> list[str]:
    bad = []
    if "error" in r:
        return ["lux error"]
    if r["wer"] > 0.05:
        bad.append(f"wer {r['wer']}")
    if r["timing_median_s"] > 0.08 or r["timing_p90_s"] > 0.18:
        bad.append(f"timing drift median {r['timing_median_s']} p90 {r['timing_p90_s']}")
    if r["timing_matched"] < 0.85 * r["caption_words"]:
        bad.append(f"timing matched {r['timing_matched']}/{r['caption_words']}")
    if abs(r["lufs"] + 14) > 0.7:
        bad.append(f"lufs {r['lufs']}")
    if r["longest_pause_s"] > 0.75:
        bad.append(f"pause {r['longest_pause_s']}")
    if not (r["first_word_ok"] and r["last_word_ok"]):
        bad.append("clipped first/last word")
    if r.get("semitones", 9) < 1.2:
        bad.append(f"flat pitch {r.get('semitones')}")
    if r.get("mos", 9) < 2.6:
        bad.append(f"mos {r.get('mos')}")
    if not 135 <= r["wpm"] <= 215:
        bad.append(f"wpm {r['wpm']}")
    return bad


def score(out: Path) -> None:
    import shutil
    import librosa
    import soundfile as sf
    rows = [json.loads(p.read_text()) for p in sorted(out.glob("*/*.check.json"))]
    try:
        import utmosv2
        mos_model = utmosv2.create_model(pretrained=True, device="cpu")
    except Exception as e:   # noqa: BLE001
        print("utmos off:", e, flush=True)
        mos_model = None
    try:
        from speechbrain.inference.speaker import EncoderClassifier
        enc = EncoderClassifier.from_hparams(source="speechbrain/spkrec-ecapa-voxceleb", savedir=str(out / ".ecapa"))
    except Exception as e:   # noqa: BLE001
        print("ecapa off:", e, flush=True)
        enc = None
    emb = {}
    for r in rows:
        if "error" in r:
            continue
        wav = out / r["channel"] / f"{r['cand']}.sample.wav"
        y, _ = librosa.load(wav, sr=16000, mono=True)
        w16 = wav.with_suffix(".16k.wav")
        sf.write(w16, y, 16000)
        if mos_model is not None:
            try:
                r["mos"] = round(float(mos_model.predict(input_path=str(w16), device="cpu")), 2)
            except Exception as e:   # noqa: BLE001
                r["mos_error"] = str(e)[:120]
        f0, voiced, _ = librosa.pyin(y, fmin=60, fmax=450, sr=16000)
        f0 = f0[voiced & ~np.isnan(f0)]
        r["f0_median_hz"] = round(float(np.median(f0)), 1) if len(f0) else 0
        r["semitones"] = round(float(np.std(12 * np.log2(f0 / np.median(f0)))), 2) if len(f0) > 10 else 0.0
        if enc is not None:
            import torch
            with torch.no_grad():
                e = enc.encode_batch(torch.from_numpy(y).unsqueeze(0)).squeeze().numpy()
            emb[(r["channel"], r["cand"])] = e / np.linalg.norm(e)
        r["faults"] = passes(r)
    # pick: passing candidates, most natural first; then refuse a pick too close to an earlier channel's pick
    order = [c for c in CFG["channels"]]
    picks: dict[str, dict] = {}
    for ch in order:
        cands = [r for r in rows if r["channel"] == ch and "error" not in r]
        cands.sort(key=lambda r: (len(r["faults"]), -r.get("mos", 0), r["wer"]))
        chosen = None
        for r in cands:
            sims = {o: float(emb[(ch, r["cand"])] @ emb[(o, p["cand"])]) for o, p in picks.items()
                    if (ch, r["cand"]) in emb and (o, p["cand"]) in emb}
            r["sim_to_picks"] = {k: round(v, 3) for k, v in sims.items()}
            if not sims or max(sims.values()) < 0.6:
                chosen = r
                break
        picks[ch] = chosen or (cands[0] if cands else None)
        if picks[ch] is None:
            picks.pop(ch)
    sim = {}
    keys = [(ch, p["cand"]) for ch, p in picks.items()] + [k for k in emb if k[0] == "storyteller"]
    for a in keys:
        for b in keys:
            if a < b and a in emb and b in emb:
                sim[f"{a[0]}~{b[0]}"] = round(float(emb[a] @ emb[b]), 3)
    pd = out / "picks"
    pd.mkdir(exist_ok=True)
    for ch, p in picks.items():
        shutil.copy(out / ch / f"{p['cand']}.sample.mp3", pd / f"{ch}.mp3")
        shutil.copy(out / ch / f"{p['cand']}.sample.wav", pd / f"{ch}.sample.wav")
        if ch != "storyteller":
            shutil.copy(out / ch / f"{p['cand']}.wav", pd / f"{ch}.ref.wav")
            shutil.copy(out / ch / f"{p['cand']}.txt", pd / f"{ch}.ref.txt")
    summary = {"rows": rows, "picks": {ch: p["cand"] for ch, p in picks.items()}, "pick_similarity": sim}
    (out / "summary.json").write_text(json.dumps(summary, indent=1, default=str))
    for r in rows:
        print(r["channel"], r["cand"], {k: r.get(k) for k in ("mos", "semitones", "f0_median_hz", "wer", "timing_median_s",
              "timing_p90_s", "lufs", "wpm", "longest_pause_s", "faults", "sim_to_picks", "error")}, flush=True)
    print("PICKS", summary["picks"], flush=True)
    print("SIMILARITY", json.dumps(sim, indent=1), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["design", "sample", "score"])
    ap.add_argument("--channel")
    ap.add_argument("--out", default="out/cv")
    a = ap.parse_args()
    out = Path(a.out)
    {"design": lambda: design(a.channel, out), "sample": lambda: sample(a.channel, out), "score": lambda: score(out)}[a.cmd]()


if __name__ == "__main__":
    main()
