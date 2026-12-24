"""A whole spoken session with the network blocked. Real: recording logic, speech recognition, matching, conversation, voice engine (muted).
Fake: the microphone, which plays computer-generated speech. python spoken_session.py"""
import json,pathlib,socket,statistics as st,sys,time
import numpy as np
H=pathlib.Path(__file__).parent; sys.path[:0]=[str(H.parent),str(H)]
from baseline import clip
SAY=["How do I go back?","It didn't work.","I'm not done yet.","Repeat.","It worked.","What is the weather today?","How do I exit WhatsApp?","Okay, it worked.","Goodbye."]
clips=[clip(s,"co.in") for s in SAY]; clips=[c[:np.flatnonzero(abs(c)>.02)[-1]+1] for c in clips]   # made online, before the block
def blocked(*a,**k): raise OSError("network blocked by test")
socket.socket.connect=blocked; socket.create_connection=blocked; socket.getaddrinfo=blocked
from voiceguide import audio as A; from voiceguide.__main__ import run; from voiceguide.guide import Guide; from voiceguide.matcher import Matcher
import sounddevice as sd; it=iter(clips); rng=np.random.default_rng(3); turn={}
class Mic:
    read_available=0
    def __init__(s,**k): s.c=next(it); s.buf=np.concatenate([np.zeros(int(.6*A.RATE)),s.c,np.zeros(20*A.RATE)]).astype("float32")+rng.normal(scale=.0008,size=int(.6*A.RATE)+len(s.c)+20*A.RATE).astype("float32"); s.i=0
    def __enter__(s): return s
    def __exit__(s,*a): turn["extra"]=(s.i-int(.6*A.RATE)-len(s.c))/A.RATE; turn["t"]=time.time()
    def read(s,n): s.i+=n; return s.buf[s.i-n:s.i,None],False
sd.InputStream=Mic; A.Ears.beep=lambda s:None
ears=A.Ears(); m=Matcher(); import comtypes.client; v=comtypes.client.CreateObject("SAPI.SpVoice"); v.Volume=0; v.Rate=10; log=[]
def listen(): turn["heard"]=ears.listen(); return turn["heard"]
def say(t):
    v.Speak(t,1)
    while v.Status.RunningState!=2 and not v.WaitUntilDone(5): pass
    if "t" in turn: log.append(dict(said=SAY[len(log)],heard=turn["heard"],reply=t,delay=round(turn["extra"]+time.time()-turn["t"],2))); print(f"USER  {log[-1]['said']}\n  heard {log[-1]['heard']!r}, replied after {log[-1]['delay']}s\n  GUIDE {t}")
    v.WaitUntilDone(-1)
run(Guide(m.find),listen,say); json.dump(log,open(H/"results/spoken_session.json","w",encoding="utf-8"),indent=1,ensure_ascii=False)
print("network blocked throughout | median delay %.1fs, longest %.1fs, turns %d"%(st.median(x["delay"] for x in log),max(x["delay"] for x in log),len(log)))
