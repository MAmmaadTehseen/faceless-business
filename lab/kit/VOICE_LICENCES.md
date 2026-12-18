# Voice and song models: licences (checked 2026-12-17)

Every model below is free and allows commercial use (monetised YouTube/Instagram/Facebook videos). Non-commercial
(NC) and "research only" licences are rejected. All run on our own GitHub runners: no paid tool, no paid voice.

## In use (opt-in per channel)

| Model | Used for | Licence | Source |
|---|---|---|---|
| Chatterbox 0.1.7 (Resemble AI, 0.5B) | human-sounding narration and cartoon character voices, from a reference clip | MIT (code and weights) | https://github.com/resemble-ai/chatterbox · https://huggingface.co/ResembleAI/chatterbox · https://pypi.org/project/chatterbox-tts/ |
| Qwen3-TTS 1.7B VoiceDesign (Alibaba Qwen) | makes each reference voice from a text description only (no real person is copied) | Apache 2.0 | https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign · https://github.com/QwenLM/Qwen3-TTS |
| faster-whisper (SYSTRAN) + Whisper small/small.en weights (OpenAI) | word timings for captions and lip sync; pronunciation check of sung words | MIT (both) | https://github.com/SYSTRAN/faster-whisper · https://github.com/openai/whisper |
| num2words | numbers and years spelled as words before speaking | LGPL 2.1 (used as an unmodified library) | https://github.com/savoirfairelinux/num2words |
| ACE-Step 1.5 (ACE Studio + StepFun) | Ten Tongues sung songs (vocals + instruments from lyrics) | MIT (code and weights; model card `license: mit`); the `acestep-v15-sft` checkpoint is the one used | https://github.com/ACE-Step/ACE-Step-1.5 · https://huggingface.co/ACE-Step/Ace-Step1.5 |
| Demucs htdemucs (Meta) | separates the singer only to check the words; never in the published audio | MIT | https://github.com/facebookresearch/demucs |
| anyascii | romanises non-Latin words (Hindi, Russian, Japanese...) for the sung-word pronunciation check | ISC | https://github.com/anyascii/anyascii |

Notes
- Chatterbox output carries Resemble's inaudible Perth watermark (an AI-audio marker). Harmless; our footer already
  says "Narration is AI-generated".
- The designed voices are synthetic people: `synthetic_media` stays as it is (no real person's voice or face is cloned).
- ACE-Step asks users to check outputs are original and disclose AI involvement; Ten Tongues descriptions keep the
  AI disclosure line.

## Considered and rejected

| Model | Why not |
|---|---|
| Higgs Audio v3 (Boson AI) | weights under a research/non-commercial licence (a creator grant exists, but production use needs a paid licence) |
| VibeVoice (Microsoft) | Microsoft's model card limits use to research and advises against commercial use; official weights withdrawn |
| YuE2 | weights CC BY-NC 4.0 |
| F5-TTS | weights CC BY-NC 4.0 |
| ACE Music v1 Flash | weights under a custom community licence (commercial use allowed below USD 500k revenue). Allowed, but it needs a GPU or a C++ CPU build; kept as a later option |
| Piper ko_KR-kss, MeloTTS Korean | NC / commercial MOU (see docs/language-channel.md) |
