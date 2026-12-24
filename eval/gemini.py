"""Gemini comparison. usage: python gemini.py list | python gemini.py plain|app <model>
plain = the bare question, one fresh request each (a proxy for asking the Gemini app; it cannot see the user's screen).
app   = the exact prompt the current Voice Guide builds. The key is read from .env and never printed. Finished answers are kept, so a rerun resumes."""
import concurrent.futures as cf,json,pathlib,re,sys,time,urllib.error,urllib.request
from dotenv import dotenv_values
H=pathlib.Path(__file__).parent; K=dotenv_values(H.parent/".env",encoding="utf-8-sig")["GEMINI_API_KEY"]; B="https://generativelanguage.googleapis.com/v1beta/"
def call(path,body=None):
    r=urllib.request.Request(B+path,json.dumps(body).encode() if body else None,{"x-goog-api-key":K,"Content-Type":"application/json"})
    return json.load(urllib.request.urlopen(r,timeout=40))
def models(): return [m["name"][7:] for m in call("models?pageSize=200")["models"] if "generateContent" in m.get("supportedGenerationMethods",[])]
def run(mode,model):
    T=json.load(open(H/"testset_v2.json",encoding="utf-8"))["questions"]; P={x["id"]:x["prompt"] for x in json.load(open(H/"results/baseline_prompts.json",encoding="utf-8"))}
    f=H/f"results/gemini_{mode}_{model}.json"; done={x["id"]:x for x in json.load(open(f,encoding="utf-8"))} if f.exists() else {}
    def one(q):
        c="I am blind and learning TalkBack on my Android phone. "+q["q"]+" What should I do? Answer briefly." if mode=="plain" else P[q["id"]]
        for n in range(3):
            try:
                t=time.time(); r=call(f"models/{model}:generateContent",{"contents":[{"parts":[{"text":c}]}]}); a="".join(p.get("text","") for p in r["candidates"][0]["content"]["parts"]).strip()
                return dict(id=q["id"],q=q["q"],want=q["answer"],answer=a,words=len(a.split()),secs=round(time.time()-t,2),model=r.get("modelVersion"),auto_ok=any(re.search(x,a,re.I|re.S) for x in q["accept"]))
            except urllib.error.HTTPError as e:
                m=e.read().decode(); err=f"{e.code} {json.loads(m)['error']['message'][:300]}" if m.startswith("{") else str(e.code)
                if e.code not in(429,500,503) or "PerDay" in m: break   # a daily limit will not clear by retrying
                time.sleep(12)
            except Exception as e: err=type(e).__name__
        print("FAILED",q["id"],err)
    with cf.ThreadPoolExecutor(3) as x:
        for r in x.map(one,[q for q in T if q["id"] not in done]):
            if r: done[r["id"]]=r; json.dump(sorted(done.values(),key=lambda x:x["id"]),open(f,"w",encoding="utf-8"),indent=1,ensure_ascii=False)
    o=sorted(done.values(),key=lambda x:x["id"])
    if o: print(mode,model,{x["model"] for x in o},"auto-correct",sum(x["auto_ok"] for x in o),"/",len(o),"| median words",sorted(x["words"] for x in o)[len(o)//2],"| median secs",sorted(x["secs"] for x in o)[len(o)//2])
if sys.argv[1]=="list": print([m for m in models() if "gemini" in m])
else: run(*sys.argv[1:])
