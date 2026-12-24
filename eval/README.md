# Voice Guide evaluation

Baseline taken 23 December 2026, before any change to the app code.

## What is tested

- **20 "I'm stuck" questions** a TalkBack beginner might ask, each with an answer taken from Google's Android Accessibility Help.
- **27 things a user might say mid-step**: 15 seen while reviewing the app, 12 new ones.
- **Speech**: the 20 questions in 3 computer-generated English accents, clean, with steady noise at 5 dB, and with other people talking at 5 dB.
- **Delay**: from the end of the user's speech to the first spoken word, excluding Gemini.

## Baseline and targets

| Metric | Baseline | Target set on 23 December |
|---|---|---|
| Correct recovery answer | 2/20 with a stand-in model (gemma3:4b, hand-checked) | 17/20 here, and 14/20 on 20 new questions worded by other people |
| Acts when the user needs help | 8/13 | 0/13 |
| Commands handled correctly | 18/27 | 25/27 |
| Delay, excluding Gemini | median 8.7 s (n=10) | median 3 s or less |
| Word error rate, other people talking | 224% (n=60 clips) | 25% or less |
| Word error rate, clean / steady noise | 2.2% / 2.2% (n=60 clips each) | 5% or less |
| Real users who recover unaided | not measured | not possible before 1 January; make no claim |

## Gemini comparison, 24 December 2026 (hand-graded)

| Setup | Right | Partly | Wrong |
|---|---|---|---|
| Current Voice Guide prompt + gemini-3.5-flash-lite | 4 | 0 | 16 |
| Bare question + gemini-3.5-flash-lite | 10 | 5 | 5 |
| Bare question + gemini-3.8-flash (7 of 20 answered) | 6 | 1 | 0 |

Grades and reasons: `results/hand_grades.json`. To finish the last row after the daily limit resets: `python gemini.py plain gemini-flash-latest`.

## Limits

- Speech is computer-generated. These are not real-user accuracy figures.
- The Gemini test used the API, not the phone app, and could not see a screen. The stronger model answered only 7 of 20 before the free daily limit.
- No blind person has tested this or worded any question.
- The builder wrote the 20 questions. Only the 20 new questions from other people can show that the app generalises.
- The "other people talking" noise is made from other test questions, which is a hard case.
- The automatic scorer looks for key phrases. Check every pass by hand: it wrongly passed question 5 for the current app.
- v1 of the test set had faulty scoring patterns. v2 fixes only those; questions and expected answe## New version, 24 December 2026

| Metric | Result | Target met? |
|---|---|---|
| Correct card, 20 frozen questions | 14 straight away, 5 after one question, 1 miss | Only if the extra question counts: 19/20. Without it, no: 14/20 |
| Correct card, 63 unseen questions (`sealed2.json`) | 43 straight away, 14 after one question, 5 offered two wrong cards, 1 wrong card | Questions were written by Gemini, not people, so the "other people" target is still open |
| Acts when the user needs help | 0/13 | Yes |
| Commands handled correctly | 27/27, known while building; 18/22 on unseen ones | Yes |
| Reply delay | median 2.4 s, longest 3.2 s (9 turns, network blocked) | Yes |
| Word error rate, clean / steady noise / other people talking | 0.9% / 1.3% / 12.8% (60 clips each) | Yes |

How the question sets were used, in order:

1. `sealed_questions.json` (written by qwen3:8b) was run once: 31 right, 11 asked, 8 refused, 13 wrong. Some of its labels are doubtful. Its valid wordings then became card examples, so it is no longer a fair test.
2. The frozen set was run several times while building. No frozen question was added as an example, but the fix for word-definition cards was made after seeing its results.
3. `sealed2.json` (written by Gemini 3.5 Flash-Lite) was opened by the test script after matching was finished. Matching has not changed since.

## Run it

```
pip install -r eval/requirements.txt
python eval/new_version.py              # frozen and sealed questions, commands
python eval/speech_new.py co.in         # also co.uk, com; needs internet to make the clips
python eval/spoken_session.py           # Windows only; whole session with the network blocked
python eval/gemini.py plain gemini-flash-latest   # needs GEMINI_API_KEY in .env
```

To repeat the old version's baseline, use Python 3.12 and `eval/requirements-baseline.txt`, then run `python baseline.py commands`, `prompts`, `speech co.in`, `delay` or `llm plain` from this folder. It reads the old code from Git.

Raw results are in `results/`. Google Text-to-Speech clips are made fresh each time, so speech results can move slightly.
