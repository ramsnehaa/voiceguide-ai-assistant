"""New listening code on the baseline's clips and noise. python speech_new.py <tld> [whisper]
Each clip gets 0.4 s of room sound first, as in real use, then runs through the real Endpointer frame by frame. Computer-generated speech."""
import json,pathlib,sys,time
import numpy as np
H=pathlib.Path(__file__).parent; sys.path[:0]=[str(H.parent),str(H)]
from baseline import T,clip,wer
import voiceguide.audio as A
tld=sys.argv[1]; A.WHISPER=sys.argv[2] if len(sys.argv)>2 else A.WHISPER
ears=A.Ears.__new__(A.Ears); from faster_whisper import WhisperModel; ears._whisper=WhisperModel(A.WHISPER,device="cpu",compute_type="int8",cpu_threads=4,local_files_only=True)
C=[clip(q["q"],tld) for q in T["questions"]]; rng=np.random.default_rng(7); o=[]; N=16*16000; PRE=int(.4*16000)
for i,q in enumerate(T["questions"]):
    for cond in("clean","steady5dB","babble5dB"):
        c=C[i]; loud=np.flatnonzero(np.abs(c)>.02); c=c[:loud[-1]+1]   # true end of speech
        a=rng.normal(scale=.0008,size=N).astype("float32"); a[PRE:PRE+len(c)]+=c; p=(C[i]**2).mean()
        if cond=="steady5dB": b=np.cumsum(rng.normal(size=N)); b-=np.convolve(b,np.ones(801)/801,"same"); a=a+b*np.sqrt(p/(b**2).mean()/10**.5)
        if cond=="babble5dB": b=sum(np.resize(C[j],N) for j in rng.choice([k for k in range(20) if k!=i],4,False)); a=a+b*np.sqrt(p/(b**2).mean()/10**.5)
        a=a.astype("float32"); e=A.Endpointer(A.room_level(a[:PRE])); n=PRE
        while not e.push(a[n:n+A.FRAME]) and n<N-A.FRAME: n+=A.FRAME
        t=time.time(); h=ears.transcribe(a[PRE:n]) if e.started else ""; s=time.time()-t; k,w=wer(q["q"],h)
        o.append(dict(id=q["id"],accent=tld,cond=cond,ref=q["q"],heard=h,errors=k,words=w,wait_after_speech=round((n-PRE-len(c))/16000,2),transcribe=round(s,2)))
json.dump(o,open(H/f"results/new_speech_{tld}_{A.WHISPER}.json","w",encoding="utf-8"),indent=1,ensure_ascii=False)
for c in("clean","steady5dB","babble5dB"):
    x=[z for z in o if z["cond"]==c]; g=lambda k:float(np.median([z[k] for z in x])); print(tld,A.WHISPER,c,"WER %.1f%%"%(100*sum(z["errors"] for z in x)/sum(z["words"] for z in x)),"perfect",sum(z["errors"]==0 for z in x),"cut off",sum(z["wait_after_speech"]<0 for z in x),"| median wait %.1fs + transcribe %.1fs"%(g("wait_after_speech"),g("transcribe")))
