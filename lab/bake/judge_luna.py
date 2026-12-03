"""LunaRoute judge, thinking off (with it on, glm-5.3 spends every token thinking and answers nothing).
Separate results file so it never clobbers bake.py. Resumable. 3 shuffled passes per item."""
import json,re,random,base64,io,time,urllib.request,pathlib
src=pathlib.Path(__file__).with_name("bake.py").read_text()
ns={"__file__":__file__}; exec(compile(src[:src.index("for k,ps in TASK.items()")],"bake_head","exec"),ns)
R,TASK,LK,Image=ns["R"],ns["TASK"],ns["LK"],ns["Image"]; M=ns["LUNA"]+ns["CLAUDE"]
OUT=pathlib.Path(__file__).with_name("judge_luna.json"); J=json.load(open(OUT)) if OUT.exists() else {}
def ask(model,prompt,imgs=()):
    c=[]
    for p in imgs:
        im=Image.open(p).convert("RGB"); im.thumbnail((1200,1200)); b=io.BytesIO(); im.save(b,"JPEG",quality=88)
        c.append({"type":"image","source":{"type":"base64","media_type":"image/jpeg","data":base64.b64encode(b.getvalue()).decode()}})
    c.append({"type":"text","text":prompt})
    q=urllib.request.Request("https://gw.lunaroute.com/v1/messages",json.dumps({"model":model,"max_tokens":3000,"thinking":{"type":"disabled"},"messages":[{"role":"user","content":c}]}).encode(),{"x-api-key":LK,"anthropic-version":"2023-06-01","content-type":"application/json","user-agent":"shorts-lab"})
    d=json.load(urllib.request.urlopen(q,timeout=300))
    return "".join(x.get("text","") for x in d["content"]),d.get("stop_reason")
def judge(step,i,ans,imgs=False):
    for n in range(3):
        key=f"{step}|{i}|{n}"
        if "scores" in J.get(key,{}): continue
        ms=list(ans); random.Random(key+"luna").shuffle(ms); L="ABCDEFGHIJ"[:len(ms)]
        tail=' Reply JSON only, every letter, like {"A":70}.'
        for a in range(2):
            try:
                if imgs: t,st=ask("glm-5.3-vision","Images are entries "+", ".join(L)+" in that order: covers for a Short 'Closest to Earth: Venus or Mercury?'. Entries may leave title space empty on purpose. Score each 0-100 for stopping power, craft, clarity and no defects."+tail,[ans[m] for m in ms])
                else: t,st=ask("glm-5.3",f"Task given: {TASK[step][i]}\n\nScore each entry 0-100 strictly (truth, follows every limit, natural, would stop a viewer)."+tail+"\n\n"+"\n\n".join(f"ENTRY {l}:\n{ans[m]}" for l,m in zip(L,ms)))
                m_=re.search(r"\{[^{}]*\}",t,re.S)
                if not m_: raise ValueError(f"no JSON, stop={st}, text={t[:80]!r}")
                j=json.loads(m_.group()); J[key]={"scores":{m:float(j[l]) for l,m in zip(L,ms)}}; break
            except Exception as e: J[key]={"err":f"{type(e).__name__} {str(e)[:120]}"}
        json.dump(J,open(OUT,"w"),indent=1); print(key,J[key],flush=True)
for s in ["ideas","hook","script","seo"]:
    for i in range(len(TASK[s])): judge(s,i,{m:R[f"{s}|{i}|{m}"]["text"] for m in M if R.get(f"{s}|{i}|{m}",{}).get("text")})
cov={k.split("|")[2]:v["file"] for k,v in R.items() if k.startswith("cover|") and "file" in v}
print("covers",list(cov)); 
if cov: judge("cover",0,cov,True)
