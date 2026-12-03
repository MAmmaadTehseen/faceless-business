"""Same three jobs on each LunaRoute chat model, plus a reachability check for the image models."""
import json,os,time,urllib.request,urllib.error
K=[l.split('=',1)[1].strip().strip('"') for l in open(os.path.expanduser('~/Documents/faceless-business/.env')) if l.startswith('LUNAROUTE_API_KEY=')][0]
def post(path,body,t=300):
    r=urllib.request.Request('https://gw.lunaroute.com'+path,json.dumps(body).encode(),{'x-api-key':K,'authorization':'Bearer '+K,'anthropic-version':'2023-06-01','content-type':'application/json','user-agent':'shorts-lab'})
    return json.load(urllib.request.urlopen(r,timeout=t))
T={'hook':'Write 5 spoken opening lines for a 30 second Short: why putting out every small forest fire can cause a huge one. One sentence, at most 14 words each, concrete, true. Number them.',
'script':'Write a 75-95 word voice-over for that Short: question first, answer last, only well established facts, simple words, end by asking viewers a question. Only the voice-over.',
'code':'Write one self-contained Remotion 4 TSX component SideBySide (1080x1920, 30 fps, 900 frames), no external assets, no Math.random: two stacked panels run a seeded grid forest-fire simulation; top lets all fires burn, bottom puts out 99%. Precompute deterministically, animate by frame, show live tree percent. Output only code.'}
out=f'lab/bench/results.json'; R=json.load(open(out)) if os.path.exists(out) else {}
for m in ['glm-5.3','glm-5.3-flash','deepseek-4.1-flash','muse-spark-open','glm-5.3-vision']:
    for k,p in T.items():
        if f'{m}/{k}' in R: continue
        t=time.time()
        try:
            d=post('/v1/messages',{'model':m,'max_tokens':12000 if k=='code' else 2500,'thinking':{'type':'disabled'},'messages':[{'role':'user','content':p}]})
            v={'ok':True,'stop':d.get('stop_reason'),'out':d['usage'].get('output_tokens'),'text':''.join(x.get('text','') for x in d['content'])}
        except Exception as e: v={'ok':False,'err':f"{type(e).__name__} {getattr(e,'code','')}"}
        v['sec']=round(time.time()-t,1); R[f'{m}/{k}']=v; json.dump(R,open(out,'w'),indent=1); print(m,k,v['ok'],v.get('stop'),v.get('out'),v['sec'],v.get('err',''),flush=True)
for m in ['flux2-klein','qwen-image-2.1','qwen-image-2512']:
    try: d=post('/v1/images/generations',{'model':m,'prompt':'flat 2D illustration of a friendly original stick figure beside a pine tree, white background','size':'1024x1024','n':1},180); s='ok '+str(list(d['data'][0]))
    except urllib.error.HTTPError as e: s=f'HTTP {e.code} {e.read()[:160]}'
    except Exception as e: s=type(e).__name__
    print(m,s,flush=True)
