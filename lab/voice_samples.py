import sys, pathlib, numpy as np, soundfile as sf
O=pathlib.Path(__file__).parent/"out/voices"; T=(O/"text.txt").read_text().strip()
if sys.argv[1]=="kokoro":
    from kokoro import KPipeline
    for n,v,l,s in [("2_kokoro_michael","am_michael","a",1.0),("3_kokoro_heart","af_heart","a",1.0),("4_kokoro_fenrir","am_fenrir","a",1.0)]:
        p=KPipeline(lang_code=l); a=np.concatenate([np.asarray(x[2]) for x in p(T,voice=v,speed=s)]); sf.write(O/f"{n}.wav",a,24000); print(n,flush=True)
else:
    import torch; from chatterbox.tts import ChatterboxTTS
    snap=next((pathlib.Path.home()/"Documents/faceless-business/experiments/avatar/voice/hf/hub/models--ResembleAI--chatterbox/snapshots").iterdir())
    m=ChatterboxTTS.from_local(snap,"cpu"); torch.manual_seed(7)
    sf.write(O/"1_chatterbox_default.wav",m.generate(T,exaggeration=0.6,cfg_weight=0.4).squeeze().numpy(),m.sr); print("stock",flush=True)
