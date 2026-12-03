"""Same text, directed line by line: emotion + pauses. arg: own|stock"""
import sys, pathlib, numpy as np, soundfile as sf, torch
from chatterbox.tts import ChatterboxTTS
B=pathlib.Path.home()/"Documents/faceless-business/experiments"; O=pathlib.Path(__file__).parent/"out/voices"
snap=next((B/"avatar/voice/hf/hub/models--ResembleAI--chatterbox/snapshots").iterdir()); m=ChatterboxTTS.from_local(snap,"cpu")
L=[("Which planet is closest to Earth?",.6,.4,.35),("Venus... or Mercury?",.7,.3,.5),("Most people say Venus.",.5,.4,.6),("But wait. Planets move!",.9,.3,.45),("So let's run the clock... and watch what happens.",.8,.3,0)]
if sys.argv[1]=="own": m.prepare_conditionals(str(B/"clone/work/ref_clean.wav"),exaggeration=.6)
out=[]
for i,(t,e,c,p) in enumerate(L):
    torch.manual_seed(20+i); w=m.generate(t,exaggeration=e,cfg_weight=c).squeeze().numpy(); k=np.where(abs(w)>.01)[0]
    out+=[w[max(0,k[0]-1500):k[-1]+2500],np.zeros(int(p*m.sr),np.float32)]
n={"own":"7_your_voice_acted","stock":"6_chatterbox_acted"}[sys.argv[1]]; sf.write(O/f"{n}.wav",np.concatenate(out),m.sr); print(n,flush=True)
