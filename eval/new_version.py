"""The new version on the frozen, sealed and off-topic questions. No network needed. python new_version.py"""
import json,pathlib,re,sys
H=pathlib.Path(__file__).parent; sys.path.insert(0,str(H.parent))
from voiceguide.commands import classify
from voiceguide.matcher import Matcher
load=lambda p: json.load(open(p,encoding="utf-8")); T=load(H/"testset_v2.json"); m=Matcher()
MAP={"DONE":"NEXT","CANCEL":"ABORT","STOP":"STOP","REPEAT":"REPEAT"}  # all else neither moves on nor cancels = WAIT
C=[dict(c,got=MAP.get(classify(c["say"]),"WAIT")) for c in T["commands"]]
for s in("seen","new"): x=[c for c in C if c["set"]==s]; print("commands",s,sum(c["got"]==c["want"] for c in x),"/",len(x))
w=[c for c in C if c["want"]=="WAIT"]; print("acted when the user needed help",sum(c["got"]!="WAIT" for c in w),"/",len(w),"| wrong:",[(c["say"],c["want"],c["got"]) for c in C if c["got"]!=c["want"]])
WANT=dict(enumerate("pause_speech open_item scroll back home answer_call previous_item black_screen speech_rate talkback_on talkback_off reading_unit notifications end_call long_press read_all recent_apps practice media explore".split(),1))
STEP={c["id"]:c["steps"][0] for c in __import__("voiceguide.matcher",fromlist=["CARDS"]).CARDS}
def judge(name,qs):
    o=[]
    for q,k in qs:
        f=[c["id"] for c in m.find(q)]; v="refused" if not f else "right" if len(f)==1 and STEP[f[0]]==STEP[k] else "asked" if k in f else "wrong"
        o.append(dict(q=q,want=k,got=f,result=v))
    print(name,{v:sum(x["result"]==v for x in o) for v in("right","asked","refused","wrong")},"n",len(o)); return o
R={"commands":C,"frozen":judge("frozen questions",[(q["q"],WANT[q["id"]]) for q in T["questions"]])}
JUNK=re.compile(r"here are|phrases|person might|criteria|responses",re.I)  # rule fixed before the sealed file was opened
R["sealed"]=judge("sealed questions",[x for x in load(H/"sealed_questions.json") if not JUNK.search(x[0])])
Z=load(H/"sealed2.json")  # written by Gemini after the rules were set; first opened by this script
R["sealed2"]=judge("SEALED 2 questions",[(q,k) for k in STEP if k in Z for q in Z[k]])
R["sealed2_commands"]=[dict(say=q,want=w,got=MAP.get(classify(q),"WAIT")) for k,w in(("command_wait","WAIT"),("command_next","NEXT"),("command_repeat","REPEAT")) for q in Z[k]]
for w in("WAIT","NEXT","REPEAT"): x=[c for c in R["sealed2_commands"] if c["want"]==w]; print("SEALED 2 commands",w,sum(c["got"]==w for c in x),"/",len(x),[(c["say"],c["got"]) for c in x if c["got"]!=w])
R["sealed2_off_topic"]=[dict(q=q,got=[c["id"] for c in m.find(q)]) for q in Z["off_topic"]]; print("SEALED 2 off-topic answered",sum(bool(x["got"]) for x in R["sealed2_off_topic"]),"/",len(Z["off_topic"]),[x for x in R["sealed2_off_topic"] if x["got"]])
off=load(H.parent/"tests/dev_questions.json")["off_topic"]; R["off_topic_dev"]=[dict(q=q,got=[c["id"] for c in m.find(q)]) for q in off]; print("off-topic answered (used in tuning)",sum(bool(x["got"]) for x in R["off_topic_dev"]),"/",len(off))
json.dump(R,open(H/"results/new_version.json","w",encoding="utf-8"),indent=1,ensure_ascii=False)
for n in("frozen","sealed2"):
    for x in R[n]:
        if x["result"]!="right": print(" ",n,x["result"],repr(x["q"]),"want",x["want"],"got",x["got"])
