"""Bake-off: Claude API vs LunaRoute models per Short step. Resumable; stops at $3.50 of Claude spend."""
import base64, io, json, os, random, re, subprocess, time, urllib.request, urllib.error, glob, pathlib
from PIL import Image
ROOT=pathlib.Path(__file__).resolve().parents[1]; O=ROOT/"out/bake"; RES=ROOT/"bake/results.json"
def env(k): return next((l.split("=",1)[1].strip().strip("\"'") for l in open(os.path.expanduser("~/Documents/faceless-business/.env")) if l.startswith(k+"=")),"")
LK,AK=env("LUNAROUTE_API_KEY"),env("ANTHROPIC_API_KEY")
PRICE={"claude-opus-5-5":(4,20),"claude-sonnet-5-5":(2,10),"claude-haiku-5-5":(.1,.5)}
CLAUDE=list(PRICE); LUNA=["glm-5.3","glm-5.3-flash","deepseek-4.1-flash","muse-spark-open","glm-5.3-vision"]; CAP=3.5
R=json.load(open(RES)) if RES.exists() else {}
def save(): json.dump(R,open(RES,"w"),indent=1)
def spent(): return sum(v.get("usd",0) for v in R.values())
def call(m,prompt,imgs=(),mt=6000):
    if m in PRICE and spent()>CAP: raise RuntimeError("claude cap")
    base,key=("https://api.anthropic.com",AK) if m in PRICE else ("https://gw.lunaroute.com",LK)
    c=[]
    for p in imgs:
        im=Image.open(p).convert("RGB"); im.thumbnail((1200,1200)); b=io.BytesIO(); im.save(b,"JPEG",quality=88)
        c.append({"type":"image","source":{"type":"base64","media_type":"image/jpeg","data":base64.b64encode(b.getvalue()).decode()}})
    c.append({"type":"text","text":prompt}); t=time.time()
    q=urllib.request.Request(base+"/v1/messages",json.dumps({"model":m,"max_tokens":mt,"messages":[{"role":"user","content":c}]}).encode(),{"x-api-key":key,"anthropic-version":"2023-06-01","content-type":"application/json","user-agent":"shorts-lab"})
    d=json.load(urllib.request.urlopen(q,timeout=400)); u=d["usage"]; pr=PRICE.get(m,(0,0))
    tx=re.sub(r".*</think>","","".join(x.get("text","") for x in d["content"]),flags=re.S).strip()
    return {"text":tx,"sec":round(time.time()-t,1),"in":u["input_tokens"],"out":u["output_tokens"],"usd":(u["input_tokens"]*pr[0]+u["output_tokens"]*pr[1])/1e6,"stop":d.get("stop_reason")}
def run(key,fn):
    if key in R and "err" not in R[key]: return
    for a in range(2):
        try: R[key]=fn(); break
        except urllib.error.HTTPError as e: R[key]={"err":f"HTTP {e.code} "+e.read()[:150].decode("utf8","ignore")}
        except Exception as e: R[key]={"err":type(e).__name__+" "+str(e)[:120]}
    save(); print(key,{k:v for k,v in R[key].items() if k!="text"},flush=True)
TOP=["Why putting out every small forest fire can cause a huge one","Run or walk in the rain: which keeps you drier?","Why adding a road can make traffic slower (Braess's paradox)"]
TASK={"ideas":["Give 8 YouTube Shorts ideas for a 2D simulation channel. Each: search phrase people type, the surprising true answer, and what moves on screen. One line each.","Give 8 YouTube Shorts ideas for a space channel that can be shown as a 2D simulation. Each: search phrase, surprising true answer, what moves. One line each."],
"hook":[f"Write 5 spoken opening lines (max 12 words, true, concrete, a question naming the thing) for a 30 second Short about: {t}. Number them." for t in TOP],
"script":[f"Write a 75-95 word voice-over for a 30 second Short about: {t}. Question first, short human reactions and pauses (commas, dashes, 'But wait.'), answer near the end, only well established facts, simple words. Only the voice-over." for t in TOP],
"seo":[f"Write a YouTube Shorts title (search phrase first, under 50 characters, does not give the answer), a 2 sentence description and 3 hashtags for: {t}." for t in TOP],
"facts":["Mark each claim TRUE or FALSE, one per line as 'n: TRUE'. 1 On average Mercury is the closest planet to Earth. 2 Venus comes closer to Earth than any other planet. 3 A day on Venus is shorter than its year. 4 The word chai spread by land routes and tea by Dutch sea trade. 5 The Great Wall is visible to the naked eye from the Moon. 6 Benford's law says 1 is the first digit about 30% of the time. 7 Saturn would float in water because its mean density is below water. 8 Lightning never strikes the same place twice. 9 Humans use only 10% of their brain. 10 Zipper merging late can shorten the queue in heavy traffic. 11 Mars is farther from the Sun than Earth. 12 Sound travels faster in water than in air."]}
TRUTH="TTFTFTTFFTTT"
for k,ps in TASK.items():
    for i,p in enumerate(ps):
        for m in LUNA+CLAUDE: run(f"{k}|{i}|{m}",lambda:call(m,p))
for m in LUNA+CLAUDE:   # deterministic: facts score
    x=R.get(f"facts|0|{m}",{})
    if "text" in x: x["score"]=round(100*sum(bool(re.search(rf"\b{i+1}\W{{1,4}}{'TRUE' if t=='T' else 'FALSE'}",x["text"],re.I)) for i,t in enumerate(TRUTH))/12)
V=[(ROOT/"out/planet/frame0.png","Answer as JSON only with keys venus_now, mercury_now, day (numbers), headline (string), earth_labelled, venus_planet_labelled (booleans: is there a name label right beside that planet in the drawing).",{"venus_now":41,"mercury_now":202,"day":0,"earth_labelled":True,"venus_planet_labelled":False}),
   (ROOT/"out/kit/v1_sheet.jpg","This is a contact sheet of 10 frames of a video. JSON only with keys: long_decimal_visible (bool), bottom_third_mostly_empty (bool), character_legs_cut_off (bool), final_orange (number in orange counter, last frame), seen_yellow_badge (bool).",{"long_decimal_visible":True,"bottom_third_mostly_empty":True,"character_legs_cut_off":True,"final_orange":49,"seen_yellow_badge":True})]
# frame0 is copied once so a later render cannot change the truth
F0=ROOT/"bake/frame0_truth.png"
if not F0.exists(): F0.write_bytes((ROOT/"out/planet/frame0.png").read_bytes())
V[0]=(F0,)+V[0][1:]
for i,(img,p,tr) in enumerate(V):
    for m in LUNA+CLAUDE:
        key=f"vision|{i}|{m}"; run(key,lambda:call(m,p,[img]))
        x=R[key]
        if "text" in x:
            try: j=json.loads(re.search(r"\{.*\}",x["text"],re.S).group()); x["score"]=round(100*sum(str(j.get(a)).lower()==str(b).lower() for a,b in tr.items())/len(tr))
            except Exception: x["score"]=0
# covers: image models draw; text models write HTML rendered by Chrome
CP="Vertical 9:16 YouTube Shorts cover, flat vector style, dark navy space background: a huge orange Venus and a huge blue Mercury racing toward a smaller Earth at the bottom, glowing sun, bold drama, clean empty area at the top for a title, no text, no logos."
for m in ["flux2-klein","qwen-image-2.1","qwen-image-2512"]:
    def img(m=m):
        t=time.time(); q=urllib.request.Request("https://gw.lunaroute.com/v1/images/generations",json.dumps({"model":m,"prompt":CP,"size":"768x1344","n":1}).encode(),{"authorization":"Bearer "+LK,"content-type":"application/json","user-agent":"shorts-lab"})
        d=json.load(urllib.request.urlopen(q,timeout=300))["data"][0]; b=base64.b64decode(d["b64_json"]) if d.get("b64_json") else urllib.request.urlopen(d["url"],timeout=120).read()
        f=O/f"cover_img_{m}.png"; f.write_bytes(b); Image.open(f).verify(); return {"file":str(f),"sec":round(time.time()-t,1),"usd":0}
    run(f"cover|0|{m}",img)
CH=sorted(glob.glob(str(ROOT.parent/"motion/node_modules/.remotion/chrome-headless-shell/**/chrome-headless-shell"),recursive=True))
for m in ["glm-5.3","glm-5.3-flash"]+["claude-opus-5-5","claude-sonnet-5-5"]:
    def html(m=m):
        x=call(m,"Write one HTML file (inline CSS and SVG only, no scripts, no external files, body exactly 1080x1920 px, no margin) that is a scroll-stopping Shorts cover: dark navy space, huge detailed Venus (orange) and Mercury (blue), small Earth, glowing sun, title 'Closest to Earth: Venus or Mercury?' in bold 100px+ text at the top, keep 150 px clear on the right and 400 px at the bottom. Output only the HTML.",mt=12000)
        h=re.sub(r"<(script|iframe|link)[^>]*>","",re.sub(r"^```\w*|```$","",x["text"].strip(),flags=re.M)); f=O/f"cover_code_{m}.html"; f.write_text(h); p=O/f"cover_code_{m}.png"
        subprocess.run([CH[-1],"--headless","--no-sandbox","--host-resolver-rules=MAP * 127.0.0.1","--hide-scrollbars","--window-size=1080,1920",f"--screenshot={p}",f.as_uri()],check=True,timeout=90,capture_output=True); Image.open(p).verify(); x["file"]=str(p); return x
    run(f"cover|0|{m}",html)
# blind judging, shuffled letters, two judges from different families; the family lead goes in the report
def judge(step,i,ans,imgs=False):
    for jm in ["claude-opus-5-5","glm-5.3-vision" if imgs else "glm-5.3"]:
        ms=list(ans); random.Random(f"{step}{i}{jm}").shuffle(ms); L="ABCDEFGHIJ"[:len(ms)]
        def go():
            if imgs: p="Images are entries "+", ".join(L)+" in that order: covers for a Short 'Closest to Earth: Venus or Mercury?'. Entries may leave title space empty on purpose. Score each 0-100 for stopping power, craft, clarity and no defects."; x=call(jm,p+" Reply JSON only like {\"A\":70}",[ans[m] for m in ms])
            else: x=call(jm,f"Task given: {TASK[step][i]}\n\nScore each entry 0-100 strictly (truth, follows every limit, natural, would stop a viewer). Reply JSON only like {{\"A\":70}}.\n\n"+"\n\n".join(f"ENTRY {l}:\n{ans[m]}" for l,m in zip(L,ms)))
            j=json.loads(re.search(r"\{[^{}]*\}",x["text"],re.S).group()); x["scores"]={m:float(j[l]) for l,m in zip(L,ms)}; return x
        run(f"judge|{step}|{i}|{jm}",go)
for s in ["ideas","hook","script","seo"]:
    for i in range(len(TASK[s])): judge(s,i,{m:R[f"{s}|{i}|{m}"]["text"] for m in LUNA+CLAUDE if R.get(f"{s}|{i}|{m}",{}).get("text")})
judge("cover",0,{k.split("|")[2]:v["file"] for k,v in R.items() if k.startswith("cover|") and "file" in v},True)
print("SPENT",round(spent(),3)); print("BAKE DONE")
