# Chant language pool: voices and licences (checked 2026-12-04)

Pool (10): es fr it hi ja zh pt (Kokoro-82M, Apache-2.0 weights) + de (Piper `de_DE-thorsten-medium`;
licence in the main repo docs/language-channel.md) + ru (Qwen3-TTS, below) + ar (Piper `ar_JO-clartts-medium`, below).
Each Short chants 5 of them; lang_counts.json rotates them.

## Russian (2026-12-18, replaces Piper `ru_RU-denis-medium`, which mispronounced common words)
- Voice: Qwen3-TTS 1.7B (https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-Base and -VoiceDesign), Apache-2.0.
  `lab/assets/voices/ru_f` and `ru_m` are synthetic: made by VoiceDesign from a text description, no real person.
- Listener that rejects misheard takes: faster-whisper (MIT) with Whisper large-v3-turbo (MIT). Code: `lab/kit/voice_ru.py`.

## Arabic, 10th slot (owner decision 2026-12-04: no Korean)
- Voice: Piper `ar_JO-clartts-medium`, https://huggingface.co/rhasspy/piper-voices/blob/main/ar/ar_JO/clartts/medium/MODEL_CARD
  Model card: "Dataset ... URL: https://www.clartts.com/ ... License: Attribution 4.0 International ... Classical Arabic
  audiobook read by one male speaker." Fine-tuned from `nl_BE-rdh-medium` (dataset "CC0 1.0 Universal").
- Dataset: ClArTTS (MBZUAI), https://huggingface.co/datasets/MBZUAI/ClArTTS, `license: cc-by-4.0`.
- CC BY 4.0 requires attribution. `lab/chant/daily.py` appends this exact line (AR_CREDIT) to the description of every
  Short whose five languages include Arabic:
  "Arabic voice: Piper ar_JO-clartts-medium, trained on the ClArTTS dataset (MBZUAI), licensed CC BY 4.0
  (https://creativecommons.org/licenses/by/4.0/)."
- Requires Piper >= 1.5 (pip `piper-tts`). Native word: Modern Standard Arabic without short-vowel marks;
  tts_text: the same word with harakat added so the voice reads it right.

## Why not Urdu, Punjabi or Korean
Urdu was dropped by the owner (spoken, too close to Hindi). Punjabi: no voice in Piper (voices.json has no `pa_*`),
none in Kokoro (languages a b e f h i j p z); Meta MMS-TTS is CC-BY-NC. Korean: no voice whose weights AND training data
are clearly cleared for commercial use (owner then chose Arabic):

| Korean option | Weights licence | Training data / other terms | Status |
|---|---|---|---|
| Piper `ko_KR-kss-medium` | (Piper) | KSS dataset: https://creativecommons.org/licenses/by-nc-sa/4.0/ (MODEL_CARD) | not allowed (NC) |
| MeloTTS-Korean (myshell-ai) | MIT | its text frontend loads `kykim/bert-kor-base`, whose README asks commercial users for an MOU | blocked |
| Kokoro-82M | Apache-2.0 | no Korean voice | n/a |
| Meta MMS-TTS kor | CC-BY-NC 4.0 | — | not allowed |
| Coqui XTTS-v2 | Coqui Public Model Licence (non-commercial) | — | not allowed |
| Supertonic 3 (Supertone) | BigScience OpenRAIL-M (commercial use allowed with use restrictions: no impersonation, must disclose AI-generated content) | training data not published; mirrors report Supertone discontinued the open project | possible, needs owner OK; risk: discontinued, data terms unknown |
| CosyVoice2-0.5B (FunAudioLLM/Alibaba) | Apache-2.0 (code + weights) | training data not published; 0.5B LLM-based, heavy on CPU runners | possible, needs owner OK; risk: data terms unknown, slow |
| OmniVoice | reported Apache-2.0 (blog only) | unknown | not verified |
| Google Cloud Text-to-Speech (ko-KR) | paid API; commercial use allowed by Google's terms; free monthly tier | needs a billing-enabled Google Cloud project + a service-account secret | commercially clean; needs owner setup |

Sources:
- https://huggingface.co/rhasspy/piper-voices/blob/main/ko/ko_KR/kss/medium/MODEL_CARD
- https://huggingface.co/myshell-ai/MeloTTS-Korean
- https://huggingface.co/Supertone/supertonic-2 , https://huggingface.co/mlx-community/supertonic-3
- https://arxiv.org/html/2412.10117 (CosyVoice 2, Korean support), https://sourceforge.net/projects/cosyvoice.mirror/ (Apache-2.0)
- https://huggingface.co/Matthijs/mms-tts-kor

## Also checked (not used)
| Candidate | Voice | Licence | Verdict |
|---|---|---|---|
| Arabic | Piper `ar_JO-kareem-*` | "See URL", no clear licence | not used |
| Turkish | Piper `tr_TR-dfki-medium` | CC BY-NC-SA 4.0 | not allowed |
| Indonesian | Piper `id_ID-news_tts-medium` | "See URL" (unclear) | not used |

## Song mode (opt-in, lab/chant/song.py, 2026-12-18)
| Part | Model | Licence | Source |
|---|---|---|---|
| Singer + backing (one AI singer sings the whole Short) | ACE-Step 1.5 (sft checkpoint) | MIT (code and weights) | https://github.com/ACE-Step/ACE-Step-1.5 · https://huggingface.co/ACE-Step/Ace-Step1.5 |
| Pronunciation gate (each language's word re-heard in that language) | faster-whisper + Whisper small | MIT | https://github.com/SYSTRAN/faster-whisper |
| Romanising for the gate | anyascii | ISC | https://github.com/anyascii/anyascii |
Rejected for singing: YuE2 (weights CC BY-NC), DiffRhythm/others with NC weights. With song mode on, no Piper/Kokoro voice
is used, so the Arabic CC BY credit line is only needed when the chant fallback ran (the build records which in
audio_stats.json "audio"). Keep the credit line in descriptions whenever Arabic is one of the languages, to be safe.
