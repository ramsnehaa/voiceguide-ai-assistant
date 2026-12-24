# Voice Guide

[![tests](https://github.com/ramsnehaa/voiceguide-ai-assistant/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/ramsnehaa/voiceguide-ai-assistant/actions/workflows/test.yml)

**Stuck in TalkBack? Say what went wrong and hear one checked step to fix it. Works without internet.**

TalkBack is the screen reader on Android phones. Its gestures are hard to learn, and in published studies beginners often needed a sighted person to get unstuck ([2015](http://web.tecnico.ulisboa.pt/hugo.nicolau/publications/2015/Rodrigues-ASSETS-2015.pdf), [2021](https://mohitjaindr.github.io/pdfs/c32-chi-2021.pdf)). Voice Guide runs on a computer beside the phone and answers in speech.

> **Not yet tested with blind users.** Every result below comes from computer-generated speech and written questions. The gestures come from Google's help pages and have not yet been checked on a real phone.

```
You:          How do I go back?
Voice Guide:  Going back. With two fingers, swipe in from the left or right edge of the screen.
You:          It didn't work.
Voice Guide:  Try this instead. With one finger, swipe down and then left, in one movement.
You:          I'm not done yet.
Voice Guide:  Take your time. Tell me when you're ready.
```

## Key numbers

| Result | What it measures | Evidence |
|---|---|---|
| **90%** | of unseen problems got the right card, or were offered it in one follow-up question | 57 of 63; 43 needed no question |
| **1.6%** | of unseen problems given a wrong card outright | 1 of 63 |
| **20 of 20** | unseen off-topic requests declined instead of guessed | written by Gemini |
| **8 → 0** | times it moved on or cancelled while the user needed help | 13 phrases, known while building |
| **72% shorter wait** | from the user finishing to the reply starting | median 8.7 s → 2.4 s; 10 and 9 turns |
| **94% fewer** | word errors with other people talking | 224% → 12.8%; 60 clips |
| **99%** | word accuracy on clear speech | 60 clips, 3 English accents |

It also completed a 9-turn spoken session **with the network blocked**. Speech was computer-generated, and the unseen questions were written by Gemini, not by users. Old and new versions were compared on the same laptop.

Check these numbers yourself: `python eval/metrics.py --check` recalculates them from the [raw results](eval/results), and it runs on every push.

## Run it

Needs Python 3.10 or newer, a microphone and a speaker.

```bash
git clone https://github.com/ramsnehaa/voiceguide-ai-assistant.git
cd voiceguide-ai-assistant
pip install -r requirements.txt
python -m voiceguide --setup    # once, with internet
python -m voiceguide            # from now on, no internet needed
```

- `--text` lets you type instead of talking.
- `--mic 1` picks another microphone. List them with `python -m sounddevice`.
- On Linux, install `espeak-ng` and `libportaudio2` first.

## How it works

```
microphone -> stop when the user stops -> Whisper -> clear command? -> yes: act on it
                                                          |
                                                          no
                                                          v
                      33 checked cards <- match by meaning -> close call: "Do you mean one, or two?"
                              |                            -> no match: "I won't guess"
                              v
                   computer's own voice
```

| File | Job |
|---|---|
| `voiceguide/cards.json` | 33 cards: 30 gesture cards with a Google help link, 3 that explain a word |
| `voiceguide/commands.py` | Tells "done" from "not done" |
| `voiceguide/matcher.py` | Matches a problem to a card by meaning |
| `voiceguide/guide.py` | The conversation, as plain text in and text out |
| `voiceguide/audio.py` | Recording, speech recognition and voice |

### Why no AI-written answers?

The first version let Gemini write the steps. When tested, a small Gemini model confidently gave wrong gestures, such as the one for screen search when asked how to go back. A blind beginner can't easily tell. So AI only *understands* the question here. The answer is always a sourced card, or "I won't guess".

## Full results

Measured on 24 December 2026 on a Ryzen 7 8840HS laptop. "Before" is the old version at commit `cfd8027`.

| | Before | After | Test |
|---|---|---|---|
| Moves on or cancels when the user needs help | 8 of 13 | **0 of 13** | 13 phrases |
| Commands handled correctly | 18 of 27 | **27 of 27** | 27 phrases, known while building |
| Reply delay | 8.7 s, plus Gemini | **2.4 s** | median, 10 and 9 turns |
| Word errors, clean speech | 2.2% | **0.9%** | 60 clips |
| Word errors, other people talking | 224% | **12.8%** | 60 clips |
| Works with the network blocked | no | **yes** | 9-turn spoken session |

**On 63 questions neither the author nor the program had seen** (written by Gemini):

| Result | Count |
|---|---|
| Right card straight away | 43 |
| Right card after one "do you mean" question | 14 |
| Offered two cards, neither right | 5 |
| Gave a wrong card outright | 1 |

It also declined all 20 off-topic requests in that set. On its 22 unseen commands it got 18 right, and none of the other 4 made it move on or cancel.

Scripts, raw answers and every limit are in [`eval/`](eval/README.md).

## Limits

- **No blind person has tested it.**
- English only, on a computer rather than the phone itself.
- It can't see the phone, so it trusts "it worked".
- Gestures vary by phone and TalkBack version. Cards offer a second way where Google lists one.
- The phone's own voice, if loud, may be picked up by the microphone.
- Google's Gemini can answer many of these questions too, and in TalkBack it can describe the screen. Voice Guide's advantages are that it works offline, only gives sourced steps, and says when it doesn't know.

## Privacy

Speech is processed on your computer. Audio is never saved or sent. There are no accounts or API keys.

## Tests

```bash
pip install pytest
python -m pytest tests
```

## Credits

Built by Sneha Ram. Uses [faster-whisper](https://github.com/SYSTRAN/faster-whisper) and [all-MiniLM-L12-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L12-v2). Gesture steps are based on [Android Accessibility Help](https://support.google.com/accessibility/android). Not affiliated with Google.
