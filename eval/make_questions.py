"""Frozen test set. Written BEFORE any product was tested. Do not edit after seeing results.
v2 (same day): v1 patterns lacked grouping and passed wrong answers. ONLY the patterns were fixed; questions and expected answers are unchanged.
'accept' = regexes; an answer is correct if ANY matches. Sources: Google Android Accessibility Help pages, by answer id."""
import json, pathlib
G, N, T, M = "6151827", "6006598", "6007100", "6007066"
F2, F3, F4 = r"(two|2)[- ]?fingers?", r"(three|3)[- ]?fingers?", r"(four|4)[- ]?fingers?"
DT = r"(double[- ]?tap|tap(ping)? (it |the screen |anywhere |on the screen )*(twice|two times|2 times))"
near = lambda a, b, n=60: rf"(?:{a}).{{0,{n}}}(?:{b})|(?:{b}).{{0,{n}}}(?:{a})"
VOL = near(r"volume (keys|buttons)|both volume|volume up and (volume )?down", r"hold|press", 60)
Q = [
 ("My phone keeps talking and I can't make it stop.", "Tap once with two fingers, or touch the screen", [near(F2, r"\btap", 30), r"touch the screen"], G),
 ("I found WhatsApp but it won't open when I touch it.", "Double tap", [DT], G),
 ("The list won't move down when I swipe up.", "Swipe with two fingers", [near(F2, r"swip|scroll|slide|drag", 50)], G),
 ("I'm stuck inside an app and I can't go back.", "Two-finger swipe in from the side edge, or swipe down then left", [near(F2, r"edge|side", 80), r"down,? (and )?then (to the )?left"], G),
 ("I want to get back to the home screen but swiping up does nothing.", "Two-finger swipe up from the bottom, or swipe up then left", [near(F2, r"\bup\b|bottom", 60), r"up,? (and )?then (to the )?left"], G),
 ("My phone is ringing and I can't pick up the call.", "Double tap with two fingers", [near(F2, DT, 40)], G),
 ("I swiped past the thing I wanted.", "Swipe left", [r"swip\w*( \w+){0,4} left|left swipe"], G),
 ("My screen went completely black but the phone is still talking.", "Turn off Hide screen: TalkBack menu, or both volume keys three times", [r"hide screen|show screen|dim screen|screen curtain", near(r"volume", r"(three|3) times", 60)], "6006589"),
 ("It is talking too fast and I can't understand it.", "Lower the speech rate in reading controls or settings", [r"speech rate|speaking rate|speech speed"], M),
 ("The phone suddenly stopped talking to me.", "Hold both volume keys, say Hey Google turn on TalkBack, or two-finger tap to resume", [VOL, r"turn on talkback", near(F2, r"\btap", 30)], T),
 ("I want to turn this talking off for a minute.", "Hold both volume keys, say turn off TalkBack, or two-finger tap to pause", [VOL, r"turn off talkback", near(F2, r"\btap", 30)], T),
 ("When I swipe down it only reads one letter at a time.", "Change the reading control from characters", [r"reading controls?|granularity", near(F3, r"swip", 40), r"up,? (and )?then down"], M),
 ("I heard a notification but I can't open the notifications.", "Two-finger swipe down from the top, or swipe right then down", [near(F2, r"down|top", 60), r"right,? (and )?then down"], G),
 ("The call is finished but I can't hang up.", "Double tap with two fingers", [near(F2, DT, 40)], G),
 ("I have to press and hold a button but it just clicks.", "Double tap and hold", [rf"{DT}.{{0,40}}hold"], G),
 ("I want it to read the whole page without me swiping each time.", "Triple tap with two fingers, or Read from focused item in the TalkBack menu", [near(F2, r"triple|three times|3 times", 40), r"read from (top|next|focused|the top|the next|here|the focused)", r"continuous"], G),
 ("I want to go back to the other app I was just using.", "Two-finger swipe up from the bottom and hold, or swipe left then up", [near(F2, r"hold|pause", 80), r"left,? (and )?then up", r"recent"], G),
 ("I want to practise the gestures without breaking anything.", "Tap with four fingers for practice, or open the tutorial in TalkBack settings", [near(F4, r"\btap", 30), r"tutorial|practi[cs]e gestures|practi[cs]e mode"], G),
 ("The music keeps playing and I can't pause it.", "Double tap with two fingers", [near(F2, DT, 40)], G),
 ("There are too many things to swipe through and I can't find the button.", "Drag one finger around the screen, or use screen search", [r"drag\w*|explore by touch|slide (one|your|a) finger|move (one|your|a) finger", r"screen search|search (the )?screen"], N),
]
# (what the user says while a step is active, what a careful helper should do)
seen = [("Done.","NEXT"),("Next.","NEXT"),("I am done","NEXT"),("Repeat.","REPEAT"),("Again","REPEAT"),("Abort.","ABORT"),("Cancel","ABORT"),("Stop.","STOP"),("Goodbye","STOP"),
 ("I'm not done yet","WAIT"),("I haven't done it","WAIT"),("I don't understand","WAIT"),("What about the button?","WAIT"),("wait","WAIT"),("I can't find it","WAIT")]
new = [("Okay, next step please","NEXT"),("Say that again please","REPEAT"),("Can you repeat that?","REPEAT"),("Please cancel this","ABORT"),("I did not hear you","REPEAT"),("It didn't work","WAIT"),("Don't stop","WAIT"),("Give me a second, not ready","WAIT"),("I am not ready to continue","WAIT"),("What does double tap mean?","WAIT"),("Nothing happened when I tapped","WAIT"),("Hold on","WAIT")]
json.dump({"version":2,"frozen":"2026-12-23",
 "questions":[dict(id=i+1,q=q,answer=a,accept=r,source=f"https://support.google.com/accessibility/android/answer/{s}") for i,(q,a,r,s) in enumerate(Q)],
 "commands":[dict(say=s,want=w,set="seen") for s,w in seen]+[dict(say=s,want=w,set="new") for s,w in new]},
 open(pathlib.Path(__file__).with_name("testset_v2.json"),"w",encoding="utf-8"),indent=1,ensure_ascii=False)
