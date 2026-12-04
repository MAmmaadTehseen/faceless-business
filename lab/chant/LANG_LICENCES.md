# Chant language pool: voices and licences (checked 2026-12-04)

Active pool (9): es fr it hi ja zh pt (Kokoro-82M, Apache-2.0 weights) + de ru (Piper `de_DE-thorsten-medium`,
`ru_RU-denis-medium`; licences in the main repo docs/language-channel.md). Each Short chants 5 of them.

## 10th slot: Urdu dropped, Punjabi not available, Korean pending an owner decision
Urdu was dropped by the owner (spoken, too close to Hindi). Punjabi: no voice in Piper (voices.json has no `pa_*`),
none in Kokoro (languages a b e f h i j p z); Meta MMS-TTS is CC-BY-NC. The owner chose Korean next, but no Korean voice
was found whose weights AND training data are clearly cleared for commercial use, so the slot stays empty.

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

## Also checked (owner's earlier fallback list, not used)
| Candidate | Voice | Licence | Verdict |
|---|---|---|---|
| Arabic | Piper `ar_JO-clartts-medium` | dataset ClArTTS "Attribution 4.0 International" (HF MBZUAI/ClArTTS: cc-by-4.0); base `nl_BE-rdh` CC0 | allowed with attribution (not used: owner chose Korean) |
| Arabic | Piper `ar_JO-kareem-*` | "See URL", no clear licence | not used |
| Turkish | Piper `tr_TR-dfki-medium` | CC BY-NC-SA 4.0 | not allowed |
| Indonesian | Piper `id_ID-news_tts-medium` | "See URL" (unclear) | not used |
