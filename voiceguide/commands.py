"""What did the user mean while a step is active?

The rule that matters: never move on or cancel unless the user clearly asked.
Whole words only, and any "not" is read before any "done".
"""
import re

NEGATIVE = {"not", "no", "nope", "never", "nothing", "cannot", "cant", "dont", "didnt", "doesnt", "wont", "isnt", "havent", "hasnt", "wasnt", "couldnt", "arent"}
QUESTION = {"what", "whats", "how", "why", "where", "which", "who", "when"}
STOP_ALL = {"stop", "exit", "quit", "goodbye", "bye", "bye bye", "good bye", "shut down", "close", "stop voice guide", "close voice guide", "exit voice guide", "stop listening", "thats all", "close assistant"}
FILLER = {"please", "ok", "okay", "now", "um", "uh", "so", "well", "thanks", "thank", "you", "just"}


def words(text: str) -> list[str]:
    return re.sub(r"[^a-z0-9 ]", " ", re.sub(r"['’]", "", text.lower())).split()


def is_stop(text: str) -> bool:
    """True only when the whole utterance means stop, so "how do I exit WhatsApp" stays a question."""
    w = words(text)
    return " ".join(w) in STOP_ALL or " ".join(x for x in w if x not in FILLER) in STOP_ALL


def classify(text: str) -> str:
    """Return STOP, REPEAT, WAIT, FAILED, OTHER, QUESTION, CANCEL, DONE or UNKNOWN."""
    w = words(text)
    s, line = set(w), f" {' '.join(w)} "
    has = lambda *phrases: any(f" {p} " in line for p in phrases)
    if is_stop(text):
        return "STOP"
    if has("not what i", "wrong one", "not that one", "something else", "different problem", "wrong answer"):
        return "OTHER"
    if has("never mind", "nevermind", "forget it"):
        return "CANCEL"
    if has("say that", "say it", "come again", "pardon", "one more time", "once more") or (s & {"repeat", "again"} and not s & {"dont"}) \
            or (s & NEGATIVE and s & {"hear", "heard", "catch"}) or line in (" what ", " sorry ", " sorry what "):
        return "REPEAT"
    if has("wait", "hold on", "hang on", "one second", "a second", "one minute", "a minute", "a moment", "one moment", "not yet", "not ready", "not done", "still trying", "slow down"):
        return "WAIT"
    if s & NEGATIVE:
        # "it didn't work", "no", "nothing happened" -> offer another way. Anything else negative -> do not act.
        failed = s <= NEGATIVE | FILLER | {"it", "that", "this"} or s & {"work", "worked", "working", "happened", "happens", "happening", "help", "helped", "nothing"}
        return "FAILED" if failed else "UNKNOWN"
    if s & QUESTION:
        return "QUESTION"
    if s & {"cancel", "abort"} or has("stop this"):
        return "CANCEL"
    if s & {"failed", "wrong", "stuck"}:
        return "FAILED"
    if s & {"done", "next", "continue", "yes", "yeah", "yep", "worked", "works", "finished", "ready", "perfect"} or has("go on", "move on", "got it", "it opened") or line in (" ok ", " okay "):
        return "DONE"
    return "UNKNOWN"
