"""Fast tests: no microphone, speaker, models or internet."""
import numpy as np
import pytest

from voiceguide.__main__ import QUIET_LIMIT, run
from voiceguide.audio import FRAME, RATE, Endpointer
from voiceguide.commands import classify, is_stop
from voiceguide.guide import BYE, UNKNOWN, Guide
from voiceguide.matcher import ASKS_MEANING, CARDS

BACK, HOME, MEDIA = ({c["id"]: c for c in CARDS}[k] for k in ("back", "home", "media"))


# Never move on or cancel by mistake. The old app failed most of these.
@pytest.mark.parametrize("said", ["I'm not done yet", "I haven't done it", "I don't understand", "What about the button?", "Don't stop", "I am not ready to continue",
                                  "What does double tap mean?", "Hold on", "wait", "It didn't work", "nothing happened", "I’m not done", "is it done?  no", "don't cancel", "abandon", "undone"])
def test_confusion_never_moves_on_or_cancels(said):
    assert classify(said) not in ("DONE", "CANCEL", "STOP")


@pytest.mark.parametrize("said, meaning", [("Done.", "DONE"), ("yes, it worked", "DONE"), ("Okay", "DONE"), ("okay next step please", "DONE"), ("Repeat.", "REPEAT"), ("I did not hear you", "REPEAT"),
                                           ("can you say that again", "REPEAT"), ("No.", "FAILED"), ("it did not work", "FAILED"), ("cancel this", "CANCEL"), ("never mind", "CANCEL"),
                                           ("that's not what I asked", "OTHER"), ("Goodbye!", "STOP"), ("", "UNKNOWN"), ("...", "UNKNOWN")])
def test_clear_commands(said, meaning):
    assert classify(said) == meaning


def test_stop_words_inside_a_question_do_not_end_the_session():
    assert is_stop("Stop.") and is_stop("okay, goodbye")
    for q in ("How do I exit WhatsApp?", "How do I stop a voice recording?", "Bluetooth is nonstop disconnecting", "how do I shut down my phone"):
        assert not is_stop(q)


def guide(*found):
    return Guide(lambda text: list(found))


def test_a_problem_gets_one_step_then_another_way_then_honesty():
    g = guide(BACK)
    assert BACK["steps"][0] in g.reply("I can't go back")
    assert BACK["steps"][1] in g.reply("it didn't work")
    assert "no other checked way" in g.reply("no")
    assert g.card is None


def test_unknown_problem_is_never_guessed():
    g = guide()
    assert g.reply("what is the weather") == UNKNOWN and g.card is None


@pytest.mark.parametrize("answer, card", [("one", BACK), ("the first one", BACK), ("two", HOME), ("Two.", HOME), ("the second", HOME)])
def test_close_call_asks_and_accepts_the_choice(answer, card):
    g = guide(BACK, HOME)
    assert "Do you mean one" in g.reply("get me out")
    assert card["steps"][0] in g.reply(answer)


def test_neither_starts_over():
    g = guide(BACK, HOME)
    g.reply("get me out")
    assert "another way" in g.reply("neither") and g.choice is None and g.card is None


def test_repeat_and_wait_stay_on_the_same_step():
    g = guide(BACK)
    g.reply("x")
    assert BACK["steps"][0] in g.reply("repeat") and "Take your time" in g.reply("wait") and g.step == 0 and g.card is BACK


def test_new_problem_mid_step_switches_only_when_clear():
    g = Guide(lambda t: [MEDIA] if "music" in t else [BACK] if "back" in t else [])
    g.reply("go back")
    assert "still on" in g.reply("what about the button") and g.card is BACK
    assert MEDIA["steps"][0] in g.reply("how do I pause the music")


def test_session_ends_politely_after_long_silence():
    said = []
    run(guide(), lambda: "", said.append)
    assert len(said) == 3 and BYE in said[-1] and QUIET_LIMIT > 5


def test_session_runs_and_stops():
    heard, said = iter(["I can't go back", "it worked", "goodbye"]), []
    run(guide(BACK), lambda: next(heard), said.append)
    assert said[-1] == BYE and len(said) == 4


def tone(seconds, loud):
    return np.random.default_rng(1).normal(scale=loud, size=int(RATE * seconds)).astype("float32")


def recorded_seconds(audio, room):
    end = Endpointer(room)
    for i in range(0, len(audio) - FRAME, FRAME):
        if end.push(audio[i:i + FRAME]):
            return (i + FRAME) / RATE, end.started
    return None, end.started


@pytest.mark.parametrize("room", [0.001, 0.03])  # quiet room, noisy room
def test_recording_stops_soon_after_speech(room):
    seconds, started = recorded_seconds(np.concatenate([tone(0.5, room), tone(2, room + 0.1), tone(6, room)]), room)
    assert started and 2.9 < seconds < 4.2


def test_short_pause_does_not_cut_the_user_off():
    seconds, _ = recorded_seconds(np.concatenate([tone(1, 0.1), tone(0.6, 0.001), tone(1, 0.1), tone(5, 0.001)]), 0.001)
    assert seconds > 2.6


def test_silence_gives_up_and_endless_noise_is_capped():
    assert recorded_seconds(tone(20, 0.001), 0.001) == (pytest.approx(8, abs=0.1), False)
    assert recorded_seconds(tone(20, 0.1), 0.001)[0] == pytest.approx(15, abs=0.1)


def test_every_card_is_complete_and_sourced():
    assert len({c["id"] for c in CARDS}) == len(CARDS)
    for c in CARDS:
        assert c["steps"] and c["title"] and len(c["examples"]) >= 3
        assert (c["source"] or "").startswith("https://support.google.com/accessibility/android/") or c["id"].startswith("what_")
        assert all(len(step.split()) <= 32 for step in c["steps"]), c["id"]
    assert ASKS_MEANING.search("What does swipe mean?") and not ASKS_MEANING.search("I swiped past it")
