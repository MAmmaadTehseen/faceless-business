"""lab/broll/score_voices.py: objective scores for the voice bake-off (EV sprint 1, 2026-12-10).

Claude cannot listen, so every candidate gets open-source measurements; the owner still makes the final call.
- naturalness: UTMOSv2 (sarulab-speech, MIT), predicted listener MOS 1-5 for synthetic speech.
- accuracy: faster-whisper (MIT) transcript vs the script -> word error rate and the words it got wrong
  (mispronounced names and numbers show up here); words per minute from Whisper's word timings.
- expressiveness: pitch variation in semitones (librosa pyin, ISC); a flat line is the robotic tell.
- pauses: longest pause and how many pauses over 0.35 s.

Usage: python lab/broll/score_voices.py --dir out/voices --input lab/broll/inputs/ev1.json
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import numpy as np


def _js(o):
    return o.item() if hasattr(o, "item") else str(o)

NUM = {"0": "zero", "1": "one", "2": "two", "3": "three", "4": "four", "5": "five", "6": "six", "7": "seven",
       "8": "eight", "9": "nine", "10": "ten"}


def words(s: str) -> list[str]:
    s = s.lower().replace(",", "")
    return [NUM.get(w, w) for w in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", s)]


def wer(ref: list[str], hyp: list[str]) -> tuple[float, list[str]]:
    """Word error rate plus the reference words that were missed or replaced."""
    n, m = len(ref), len(hyp)
    dp = np.zeros((n + 1, m + 1), int)
    dp[:, 0] = range(n + 1)
    dp[0, :] = range(m + 1)
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            dp[i, j] = min(dp[i - 1, j] + 1, dp[i, j - 1] + 1, dp[i - 1, j - 1] + (ref[i - 1] != hyp[j - 1]))
    i, j, wrong = n, m, []
    while i > 0 and j > 0:
        if ref[i - 1] == hyp[j - 1] and dp[i, j] == dp[i - 1, j - 1]:
            i, j = i - 1, j - 1
        elif dp[i, j] == dp[i - 1, j - 1] + 1:
            wrong.append(f"{ref[i - 1]}->{hyp[j - 1]}")
            i, j = i - 1, j - 1
        elif dp[i, j] == dp[i - 1, j] + 1:
            wrong.append(f"{ref[i - 1]}->(missing)")
            i -= 1
        else:
            j -= 1
    return round(dp[n, m] / max(1, n), 3), wrong[::-1]


JUDGE_PROMPT = """You are a strict casting director judging a voice-over for a YouTube Short. Listen to the whole clip.
The script it should read: {script}
Answer in JSON only:
{{"human_likeness": 1-10 (10 = indistinguishable from a real human narrator; 5 = clearly synthetic but pleasant; 1 = robotic),
  "engaging": 1-10 (would a viewer keep listening),
  "ai_tells": [{{"t": "seconds", "what": "the specific giveaway: flat cadence, wrong stress, robotic ending, no breaths, odd pause, mispronounced word ..."}}],
  "best_thing": "one short phrase",
  "verdict": "one sentence"}}"""


def gemini_judge(path: Path, script: str) -> dict:
    """An audio LLM listens to the clip (Gemini free tier). Good at word errors, weaker on prosody: one signal of several."""
    import base64
    import os
    import time
    import urllib.request
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        return {}
    body = {"contents": [{"parts": [{"inline_data": {"mime_type": "audio/mp3", "data": base64.b64encode(path.read_bytes()).decode()}},
                                    {"text": JUDGE_PROMPT.format(script=script)}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0}}
    for model in ("gemini-3.8-flash", "gemini-3.1-flash", "gemini-2.5-flash"):
        try:
            req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
                                         data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=120) as r:
                txt = json.loads(r.read())["candidates"][0]["content"]["parts"][0]["text"]
            time.sleep(6)   # free-tier rate limit
            return {**json.loads(txt), "judge_model": model}
        except Exception as e:
            last = str(e)[:120]
            time.sleep(6)
    return {"judge_error": last}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--input", required=True)
    a = ap.parse_args()
    d = json.loads(Path(a.input).read_text())
    ref = words(" ".join(d["narration"]))
    files = sorted(Path(a.dir).rglob("*.mp3"))
    if not files:
        raise SystemExit("no voice files found")

    import librosa
    import utmosv2
    from faster_whisper import WhisperModel
    try:   # optional extras: a missing package must not stop the scoring
        from audiobox_aesthetics.infer import initialize_predictor
        aes = initialize_predictor()
    except Exception as e:
        print("aesthetics off:", e)
        aes = lambda items: [{}]
    detector = lambda path: []   # dropped: the open detector flagged nothing on modern TTS (round 3)
    try:
        mos_model = utmosv2.create_model(pretrained=True, device="cpu")
    except TypeError:
        mos_model = utmosv2.create_model(pretrained=True)
    asr = WhisperModel("small.en", device="cpu", compute_type="int8")

    rows = []
    for f in files:
        y, sr = librosa.load(f, sr=16000, mono=True)
        wav16 = f.with_suffix(".16k.wav")
        import soundfile as sf
        sf.write(wav16, y, 16000)
        try:
            mos = float(mos_model.predict(input_path=str(wav16), device="cpu"))
        except TypeError:
            mos = float(mos_model.predict(input_path=str(wav16)))
        segs, _ = asr.transcribe(y.astype(np.float32), word_timestamps=True, beam_size=5)   # array, not path: PyAV version clash
        ws = [w for s in segs for w in (s.words or [])]
        hyp = words(" ".join(w.word for w in ws))
        err, wrong = wer(ref, hyp)
        speech = (ws[-1].end - ws[0].start) if ws else 0
        gaps = [b.start - a.end for a, b in zip(ws, ws[1:])]
        f0, voiced, _ = librosa.pyin(y, fmin=60, fmax=400, sr=16000)
        f0 = f0[voiced & ~np.isnan(f0)]
        semis = float(np.std(12 * np.log2(f0 / np.median(f0)))) if len(f0) > 10 else 0.0
        try:
            a = aes([{"path": str(wav16)}])[0]
            aesth = {"production_quality": round(float(a.get("PQ", 0)), 2), "content_enjoyment": round(float(a.get("CE", 0)), 2)}
        except Exception as e:
            aesth = {"aesthetics_error": str(e)[:80]}
        try:
            det = {d["label"].lower(): round(float(d["score"]), 3) for d in detector(str(wav16))}
            fake = next((v for k, v in det.items() if "fake" in k or "spoof" in k or "synth" in k), None)
        except Exception as e:
            fake = None
        judge = gemini_judge(f, " ".join(d["narration"]))
        meta_p = f.with_suffix(".json")
        meta = json.loads(meta_p.read_text()) if meta_p.exists() else {}
        rows.append({"name": f.stem, "naturalness_mos": round(mos, 2), "word_error_rate": err, "wrong_words": wrong[:12],
                     "wpm": round(len(ws) / speech * 60, 1) if speech else None,
                     "pitch_variation_semitones": round(semis, 2),
                     "longest_pause_s": round(max(gaps), 2) if gaps else None,
                     "pauses_over_0_35s": sum(g > 0.35 for g in gaps),
                     **aesth, "detector_says_ai": fake,
                     "judge_human_likeness": judge.get("human_likeness"), "judge_engaging": judge.get("engaging"),
                     "judge_tells": judge.get("ai_tells", [])[:5], "judge_verdict": judge.get("verdict") or judge.get("judge_error"),
                     "licence": meta.get("licence"), "engine": meta.get("engine"), "rtf": meta.get("rtf")})
        wav16.unlink()
        print(json.dumps(rows[-1], default=_js), flush=True)
    # rank: naturalness first, and any voice that garbles the script (WER > 8 %) sinks to the bottom
    # rank: garbled scripts sink; then the listening judge (human-likeness), then predicted MOS
    rows.sort(key=lambda r: (r["word_error_rate"] > 0.08, -(r["judge_human_likeness"] or 0), -r["naturalness_mos"]))
    Path(a.dir, "scores.json").write_text(json.dumps(rows, indent=1, default=_js))
    lines = ["| voice | judge: human (1-10) | judge: engaging | MOS (1-5) | AI-detector | quality | word errors | wpm | pitch var | verdict |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    lines += [f"| {r['name']} | {r['judge_human_likeness']} | {r['judge_engaging']} | {r['naturalness_mos']} | {r['detector_says_ai']} | "
              f"{r.get('production_quality')} | {r['word_error_rate']:.0%} | {r['wpm']} | {r['pitch_variation_semitones']} | {r['judge_verdict']} |" for r in rows]
    Path(a.dir, "scores.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
