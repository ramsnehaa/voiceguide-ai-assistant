"""The conversation. Text in, text out: no microphone, speaker or network, so every path is testable."""
from .commands import classify, is_stop, words

HELLO = "Hello. I'm Voice Guide. Tell me what is going wrong with your phone."
CHOICES = "Say it worked, it didn't work, or repeat."
UNKNOWN = "I don't have a checked answer for that, so I won't guess. Try saying it another way, or ask someone you trust."
BYE = "Goodbye."


class Guide:
    def __init__(self, find):
        self.find = find  # callable: text -> [], [card] or [card, card]
        self.card = None
        self.choice = None  # two cards we are asking about
        self.step = 0
        self.finished = False

    def reply(self, text: str) -> str:
        if is_stop(text):
            self.finished = True
            return BYE
        if self.choice:
            return self._chosen(text)
        return self._during_step(text) if self.card else self._new_problem(text)

    def _new_problem(self, text: str) -> str:
        cards = self.find(text)
        if not cards:
            return UNKNOWN
        if len(cards) == 2:
            self.card, self.choice = None, cards
            return self._ask()
        return self._start(cards[0])

    def _start(self, card: dict) -> str:
        self.card, self.step, self.choice = card, 0, None
        return self._say(f"{card['title']}.")

    def _ask(self) -> str:
        first, second = self.choice
        return f"Do you mean one, {first['title'].lower()}, or two, {second['title'].lower()}? Say one, two, or neither."

    def _chosen(self, text: str) -> str:
        w = set(words(text))
        one, two = bool(w & {"one", "1", "first", "won"}), bool(w & {"two", "2", "second", "too", "to"} and len(w) <= 4)
        if one != two:
            return self._start(self.choice[0 if one else 1])
        if w & {"neither", "none", "no", "cancel"}:
            self.choice = None
            return "All right. Tell me the problem another way."
        if classify(text) in ("REPEAT", "WAIT"):
            return self._ask()
        named = self.find(text)  # they may name it instead: "answering a call"
        if len(named) == 1:
            return self._start(named[0])
        return self._ask()

    def _say(self, lead: str) -> str:
        return f"{lead} {self.card['steps'][self.step]} {CHOICES}"

    def _close(self, text: str) -> str:
        self.card = None
        return text

    def _during_step(self, text: str) -> str:
        meaning = classify(text)
        if meaning == "DONE":
            return self._close("Good. What else can I help with?")
        if meaning == "CANCEL":
            return self._close("Cancelled. What else can I help with?")
        if meaning == "OTHER":
            return self._close("Sorry, I misunderstood. Tell me the problem another way.")
        if meaning == "REPEAT":
            return self._say("Again.")
        if meaning == "WAIT":
            return "Take your time. Tell me when you're ready."
        if meaning == "FAILED":
            if self.step + 1 < len(self.card["steps"]):
                self.step += 1
                return self._say("Try this instead.")
            return self._close("I'm sorry, I have no other checked way to do that. Phones differ, so ask someone you trust. What else can I help with?")
        # A question or a new problem in the middle of a step: switch only if a different card clearly fits.
        cards = self.find(text)
        if len(cards) == 1 and cards[0] is not self.card:
            return self._start(cards[0])
        return f"I'm still on {self.card['title'].lower()}. {CHOICES}"
