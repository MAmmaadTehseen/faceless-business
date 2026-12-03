"""Finishes the bake-off: reruns blank LunaRoute answers with thinking off, makes the covers with system Chrome,
then rejudges what changed (3 shuffled passes, Claude and LunaRoute). Saves into results.json (bake.py must be stopped)."""
import json,re,random,base64,io,time,urllib.request,pathlib,subprocess,tempfile,shutil
src=pathlib.Path(__file__).with_name("bake.py").read_text()
ns={"__file__":__file__}; exec(compile(src[:src.index("for k,ps in TASK.items()")],"h","exec"),ns)
R,TASK,LK,Image,O,ROOT,TRUTH=(ns[k] for k in "R TASK LK Image O ROOT TRUTH".split()); call,save,run,spent=ns["call"],ns["save"],ns["run"],ns["spent"]
M=ns["LUNA"]+ns["CLAUDE"]; CAP=3.5
vs=src.index("V=[("); exec(compile(src[vs:src.index("\n",src.index("V[0]=(F0,)"))],"v","exec"),ns); V=ns["V"]
cp=src[src.index("CP="):]; exec(cp[:cp.index("\n")],ns); CP=ns["CP"]
pr=src[src.index('"Write one HTML file'):]; HP=json.loads(pr[:pr.index('Output only the HTML."')+len('Output only the HTML."')])
def luna(m,prompt,imgs=(),mt=6000):
    c=[]
    for p in imgs:
        im=Image.open(p).convert("RGB"); im.thumbnail((1200,1200)); b=io.BytesIO(); im.save(b,"JPEG",quality=88)
        c.append({"type":"image","source":{"type":"base64","media_type":"image/jpeg","data":base64.b64encode(b.getvalue()).decode()}})
    c.append({"type":"text","text":prompt}); t=time.time()
    q=urllib.request.Request("https://gw.lunaroute.com/v1/messages",json.dumps({"model":m,"max_tokens":mt,"thinking":{"type":"disabled"},"messages":[{"role":"user","content":c}]}).encode(),{"x-api-key":LK,"anthropic-version":"2023-06-01","content-type":"application/json","user-agent":"shorts-lab"})
    d=json.load(urllib.request.urlopen(q,timeout=400)); u=d["usage"]
    return {"text":"".join(x.get("text","") for x in d["content"]).strip(),"sec":round(time.time()-t,1),"in":u["input_tokens"],"out":u["output_tokens"],"usd":0,"stop":d.get("stop_reason"),"thinking_off":True}
changed=set()
for k in list(R):
    s,i,m=(k.split("|")+["",""])[:3]
    if s in ("ideas","hook","script","seo","facts","vision") and m in ns["LUNA"] and not R[k].get("text"):
        i=int(i); x=None
        try:
            x=luna(m,*( (V[i][1],[V[i][0]]) if s=="vision" else (TASK[s][i],) ))
            if s=="facts": x["score"]=round(100*sum(bool(re.search(rf"\b{n+1}\W{{1,4}}{'TRUE' if t=='T' else 'FALSE'}",x["text"],re.I)) for n,t in enumerate(TRUTH))/12)
            if s=="vision":
                j=json.loads(re.search(r"\{.*\}",x["text"],re.S).group()); tr=V[i][2]; x["score"]=round(100*sum(str(j.get(a)).lower()==str(b).lower() for a,b in tr.items())/len(tr))
            R[k]=x; changed.add((s,i))
        except Exception as e: print(k,"ERR",type(e).__name__,str(e)[:150])
        save(); print(k,x and (len(x["text"]),x["stop"],x.get("score")),flush=True)
def shot(html,png):
    d=tempfile.mkdtemp()
    subprocess.run(["google-chrome","--headless=new","--no-sandbox","--disable-gpu","--no-first-run","--host-resolver-rules=MAP * 127.0.0.1","--hide-scrollbars","--window-size=1080,1920",f"--user-data-dir={d}",f"--screenshot={png}",html.as_uri()],check=True,timeout=60,capture_output=True)
    shutil.rmtree(d,True); Image.open(png).verify()
for m,size in [("qwen-image-2.1","720x1280"),("qwen-image-2512","720x1280")]:
    def img():
        t=time.time(); q=urllib.request.Request("https://gw.lunaroute.com/v1/images/generations",json.dumps({"model":m,"prompt":CP,"size":size,"n":1}).encode(),{"authorization":"Bearer "+LK,"content-type":"application/json","user-agent":"shorts-lab"})
        d=json.load(urllib.request.urlopen(q,timeout=300))["data"][0]; b=base64.b64decode(d["b64_json"]) if d.get("b64_json") else urllib.request.urlopen(d["url"],timeout=120).read()
        f=O/f"cover_img_{m}.png"; f.write_bytes(b); Image.open(f).verify(); return {"file":str(f),"sec":round(time.time()-t,1),"usd":0}
    run(f"cover|0|{m}",img)
for m in ["glm-5.3","glm-5.3-flash","claude-opus-5-5","claude-sonnet-5-5"]:
    def code():
        f=O/f"cover_code_{m}.html"; png=O/f"cover_code_{m}.png"; x={"usd":0,"note":"html from bake.py run; its tokens were not logged"}
        if not f.exists() or f.stat().st_size<500:
            if m.startswith("claude"): raise RuntimeError("html missing")
            x=luna(m,HP,mt=12000); f.write_text(re.sub(r"<(script|iframe|link)[^>]*>","",re.sub(r"^```\w*|```$","",x["text"].strip(),flags=re.M)))
        shot(f,png); x["file"]=str(png); return x
    run(f"cover|0|{m}",code)
JL=json.load(open(ROOT/"bake/judge_luna.json")); JC={}
JCF=ROOT/"bake/judge_claude.json"
if JCF.exists(): JC=json.load(open(JCF))
def judge(step,i,ans,imgs=False):
    for n in range(3):
        key=f"{step}|{i}|{n}"; ms=list(ans); random.Random(key+"fin").shuffle(ms); L="ABCDEFGHIJ"[:len(ms)]; tail=' Reply JSON only, every letter, like {"A":70}.'
        p=("Images are entries "+", ".join(L)+" in that order: covers for a Short 'Closest to Earth: Venus or Mercury?'. Entries may leave title space empty on purpose. Score each 0-100 for stopping power, craft, clarity and no defects."+tail) if imgs else f"Task given: {TASK[step][i]}\n\nScore each entry 0-100 strictly (truth, follows every limit, natural, would stop a viewer)."+tail+"\n\n"+"\n\n".join(f"ENTRY {l}:\n{ans[x]}" for l,x in zip(L,ms))
        im=[ans[x] for x in ms] if imgs else []
        for J,fn in ((JL,lambda:luna("glm-5.3-vision" if imgs else "glm-5.3",p,im,3000)),(JC,lambda:call("claude-opus-5-5",p,im,mt=3000))):
            try:
                x=fn(); j=json.loads(re.search(r"\{[^{}]*\}",x["text"],re.S).group()); J[key]={"scores":{x_:float(j[l]) for l,x_ in zip(L,ms)},"usd":x["usd"]}
            except Exception as e: J[key]={"err":f"{type(e).__name__} {str(e)[:120]}"}
            print("luna" if J is JL else "claude",key,J[key],flush=True)
        json.dump(JL,open(ROOT/"bake/judge_luna.json","w"),indent=1); json.dump(JC,open(JCF,"w"),indent=1)
todo=changed|{("seo",2)}
for s in ["ideas","hook","script","seo"]:
    for i in range(len(TASK[s])):
        if (s,i) in todo: judge(s,i,{m:R[f"{s}|{i}|{m}"]["text"] for m in M if R.get(f"{s}|{i}|{m}",{}).get("text")})
judge("cover",0,{k.split("|")[2]:v["file"] for k,v in R.items() if k.startswith("cover|") and "file" in v},True)
print("SPENT extra judge",sum(v.get("usd",0) for v in JC.values()))
