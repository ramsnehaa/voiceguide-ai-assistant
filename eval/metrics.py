"""Recalculate the README's headline numbers from the raw results. Needs only Python.

python eval/metrics.py           print them
python eval/metrics.py --check   fail if the README says anything different"""
import json
import statistics as st
import sys
from pathlib import Path

HERE = Path(__file__).parent
load = lambda name: json.loads((HERE / "results" / name).read_text(encoding="utf-8"))
ACCENTS = ("co.in", "co.uk", "com")


def word_errors(pattern: str, condition: str) -> tuple[float, int]:
    clips = [c for a in ACCENTS for c in load(pattern.format(a)) if c["cond"] == condition]
    return 100 * sum(c["errors"] for c in clips) / sum(c["words"] for c in clips), len(clips)


def rows() -> list[str]:
    new = load("new_version.json")
    unseen = [q["result"] for q in new["sealed2"]]
    n, right, asked = len(unseen), unseen.count("right"), unseen.count("asked")
    outright = sum(q["result"] == "wrong" and len(q["got"]) == 1 for q in new["sealed2"])
    off = new["sealed2_off_topic"]
    acted = lambda cs: sum(c["got"] != "WAIT" for c in cs if c["want"] == "WAIT")
    old_commands, waits = load("baseline_commands.json"), sum(c["want"] == "WAIT" for c in new["commands"])
    old_delays = [d["total_without_gemini"] for d in load("baseline_delay.json")]
    old_delay = st.median(old_delays)
    turns = load("spoken_session.json")
    delay = st.median(t["delay"] for t in turns)
    (old_noise, clips), (noise, _), (clean, _) = (word_errors("baseline_speech_{}.json", "babble5dB"),
        word_errors("new_speech_{}_base.en.json", "babble5dB"), word_errors("new_speech_{}_base.en.json", "clean"))
    return [
        f"| **{100 * (right + asked) / n:.0f}%** | of unseen problems got the right card, or were offered it in one follow-up question | {right + asked} of {n}; {right} needed no question |",
        f"| **{100 * outright / n:.1f}%** | of unseen problems given a wrong card outright | {outright} of {n} |",
        f"| **{sum(not q['got'] for q in off)} of {len(off)}** | unseen off-topic requests declined instead of guessed | written by Gemini |",
        f"| **{acted(old_commands)} → {acted(new['commands'])}** | times it moved on or cancelled while the user needed help | {waits} phrases, known while building |",
        f"| **{100 * (old_delay - delay) / old_delay:.0f}% shorter wait** | from the user finishing to the reply starting | median {old_delay:.1f} s → {delay:.1f} s; {len(old_delays)} and {len(turns)} turns |",
        f"| **{100 * (old_noise - noise) / old_noise:.0f}% fewer** | word errors with other people talking | {old_noise:.0f}% → {noise:.1f}%; {clips} clips |",
        f"| **{100 - clean:.0f}%** | word accuracy on clear speech | {clips} clips, 3 English accents |",
    ]


if __name__ == "__main__":
    table = rows()
    print("\n".join(table))
    if "--check" in sys.argv:
        readme = (HERE.parent / "README.md").read_text(encoding="utf-8")
        wrong = [r for r in table if r not in readme]
        if wrong:
            sys.exit("README does not match the raw results:\n" + "\n".join(wrong))
        print("README matches the raw results.")
