"""Baseline for the OLD app, read from Git commit cfd8027 so it stays repeatable. usage: python baseline.py commands|prompts|speech <tld>|delay
Speech is computer-generated (gTTS), so results are NOT real-user accuracy."""
import ast,contextlib,io,json,os,pathlib,re,subprocess,sys,time
H=pathlib.Path(__file__).parent; APP=H/"_old_app"; R=H/"results"; T=json.load(open(H/"testset_v2.json",encoding="utf-8"))
CONDS=("clean","steady5dB","babble5dB")
def dump(n,o): json.dump(o,open(R/f"baseline_{n}.json","w",encoding="utf-8"),indent=1,ensure_ascii=False)
def old_app():
    for f in("app.py","rag/query.py"):
        p=APP/f; p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(subprocess.run(["git","-C",str(H.parent),"show","cfd8027:voice_rag_blind_assistant/"+f],capture_output=True,check=True).stdout)
def commands():
    from difflib import SequenceMatcher
    t=ast.parse((APP/"app.py").read_text(encoding="utf-8")); g={"re":re,"SequenceMatcher":SequenceMatcher}
    keep=[n for n in t.body if isinstance(n,ast.FunctionDef) and n.name in("fuzzy_match","detect_command") or isinstance(n,ast.Assign) and getattr(n.targets[0],"id","").endswith(("_COMMANDS","STOP_WORDS"))]
    exec(compile(ast.Module(keep,[]),"app.py","exec"),g); d=g["detect_command"]
    def route(x):   # same order as do_think()
        l=x.lower().strip()
        for n,c in(("CLOSE","CLOSE_COMMANDS"),("ABORT","ABORT_COMMANDS"),("NEXT","DONE_COMMANDS"),("REPEAT","REPEAT_COMMANDS")):
            if d(l,g[c]): return n
        return "STOP" if any(w in l for w in g["STOP_WORDS"]) else "WAIT"
    o=[dict(c,got=route(c["say"])) for c in T["commands"]]; dump("commands",o)
    for s in("seen","new"): x=[c for c in o if c["set"]==s]; print(s,sum(c["got"]==c["want"] for c in x),"/",len(x))
    w=[c for c in o if c["want"]=="WAIT"]; print("wrongly acted when user needed help:",sum(c["got"]!="WAIT" for c in w),"/",len(w)); print("wrong:",[(c["say"],c["got"]) for c in o if c["got"]!=c["want"]])
def index():
    from langchain_community.embeddings import HuggingFaceEmbeddings; from langchain_community.vectorstores import FAISS; from langchain.text_splitter import RecursiveCharacterTextSplitter
    docs=subprocess.run(["git","-C",str(H.parent),"show","e3dc5dc^:voice_rag_blind_assistant/data/docs.txt"],capture_output=True,text=True,encoding="utf-8",check=True).stdout
    return FAISS.from_texts(RecursiveCharacterTextSplitter(chunk_size=500,chunk_overlap=50).split_text(docs),HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2"))
def prompts():
    sys.path.insert(0,str(APP)); from rag.query import ask_question; ix=index(); o=[]
    class L:
        def generate_content(s,p): s.p=p; return type("A",(),{"text":"x"})
    for q in T["questions"]:
        l=L(); 
        with contextlib.redirect_stdout(io.StringIO()): ask_question(q["q"],ix,l)
        info=l.p.split("Information:\n")[1].split("User question:")[0]
        o.append(dict(id=q["id"],q=q["q"],prompt=l.p,hint=l.p.split("\n")[0],answer_in_knowledge=any(re.search(a,info,re.I|re.S) for a in q["accept"])))
    dump("prompts",o); print("answer present in retrieved knowledge:",sum(x["answer_in_knowledge"] for x in o),"/",len(o),[x["id"] for x in o if x["answer_in_knowledge"]]); print("forced to a wrong task:",[(x["id"],x["hint"]) for x in o if x["hint"].startswith("The user")])
def clip(t,tld):
    os.environ["SDL_AUDIODRIVER"]="dummy"; import pygame; from gtts import gTTS
    if not pygame.mixer.get_init(): pygame.mixer.init(16000,-16,1)
    b=io.BytesIO(); gTTS(t,lang="en",tld=tld).write_to_fp(b); b.seek(0)
    return pygame.sndarray.array(pygame.mixer.Sound(b)).astype("float32").reshape(-1)/32768
def norm(s): return re.sub(r"[^a-z0-9 ]","",s.lower().replace("’","'").replace("practice","practise")).split()
def wer(r,h):
    r,h=norm(r),norm(h); d=list(range(len(h)+1))
    for i,x in enumerate(r,1):
        p,d[0]=d[0],i
        for j,y in enumerate(h,1): p,d[j]=d[j],min(d[j]+1,d[j-1]+1,p+(x!=y))
    return d[-1],len(r)
def speech(tld):
    import numpy as np,torch,whisper; torch.set_num_threads(3); m=whisper.load_model("base"); C=[clip(q["q"],tld) for q in T["questions"]]; o=[]; rng=np.random.default_rng(7)
    for i,q in enumerate(T["questions"]):
        for cond in CONDS:
            a=np.zeros(160000,"float32"); n=min(len(C[i]),160000); a[:n]=C[i][:n]
            if cond=="steady5dB":  # brown-ish hum/traffic-like noise, no speech
                b=np.cumsum(rng.normal(size=160000)); b-=np.convolve(b,np.ones(801)/801,"same"); a=a+b*np.sqrt((C[i]**2).mean()/(b**2).mean()/10**.5)
            if cond=="babble5dB":
                b=sum(np.resize(C[j],160000) for j in rng.choice([k for k in range(20) if k!=i],4,False)); a=a+b*np.sqrt((C[i]**2).mean()/(b**2).mean()/10**.5)
            h=m.transcribe(a.astype("float32"),fp16=False,language="en",condition_on_previous_text=False)["text"].strip(); e,n=wer(q["q"],h); o.append(dict(id=q["id"],accent=tld,cond=cond,ref=q["q"],heard=h,errors=e,words=n))
    dump("speech_"+tld,o)
    for c in CONDS: x=[z for z in o if z["cond"]==c]; print(tld,c,"WER %.1f%%"%(100*sum(z["errors"] for z in x)/sum(z["words"] for z in x)),"perfect",sum(z["errors"]==0 for z in x),"/ 20")
def delay():
    import numpy as np,whisper; m=whisper.load_model("base"); o=[]
    for q in T["questions"][:10]:
        c=clip(q["q"],"co.in"); a=np.zeros(160000,"float32"); a[:len(c)]=c[:160000]
        t=time.time(); m.transcribe(a,fp16=False,language="en",condition_on_previous_text=False); w=time.time()-t
        t=time.time(); clip("Step 1 of 5.","com"); s=time.time()-t; k=10-len(c)/16000; o.append(dict(id=q["id"],silent_wait=k,whisper=w,tts=s,total_without_gemini=k+w+s))
    dump("delay",o); v=sorted(x["total_without_gemini"] for x in o); print("delay after user stops speaking, without Gemini: median %.1fs min %.1f max %.1f n=%d"%((v[4]+v[5])/2,v[0],v[-1],len(v)))
def llm(mode,model="gemma3:4b"):
    """mode=plain: the bare question. mode=app: the exact prompt the current app builds, plus its system rules."""
    import urllib.request
    P={x["id"]:x["prompt"] for x in json.load(open(R/"baseline_prompts.json",encoding="utf-8"))}; o=[]
    for q in T["questions"]:
        c="I am blind and learning TalkBack on my Android phone. "+q["q"]+" What should I do? Answer briefly." if mode=="plain" else P[q["id"]]
        t=time.time(); r=urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:11434/api/generate",json.dumps(dict(model=model,prompt=c,stream=False,options=dict(temperature=0,seed=7,num_predict=220))).encode()),timeout=120)
        a=json.load(r)["response"].strip(); o.append(dict(id=q["id"],q=q["q"],want=q["answer"],answer=a,words=len(a.split()),secs=time.time()-t,auto_ok=any(re.search(x,a,re.I|re.S) for x in q["accept"])))
        dump(f"llm_{mode}_{model.replace(':','-')}",o)
    print(mode,model,"auto-correct",sum(x["auto_ok"] for x in o),"/",len(o),"| median words",sorted(x["words"] for x in o)[len(o)//2],"| median secs %.1f"%sorted(x["secs"] for x in o)[len(o)//2])
if __name__=="__main__":
    old_app(); globals()[sys.argv[1]](*sys.argv[2:])
