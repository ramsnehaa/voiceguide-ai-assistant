"""python -m voiceguide            talk to it
python -m voiceguide --setup    download the two models once (needs internet)
python -m voiceguide --text     type instead of talking"""
import argparse
import sys

from .guide import BYE, HELLO, Guide

QUIET_LIMIT = 20  # about three minutes of silence


def run(guide: Guide, listen, say) -> None:
    """The whole session. listen() returns text, or "" for silence."""
    say(HELLO + " Speak after the beep.")
    silent = 0
    while not guide.finished:
        text = listen()
        if text.strip():
            silent = 0
            say(guide.reply(text))
            continue
        silent += 1
        if silent == 1:
            say("I didn't hear anything. Speak after the beep.")
        elif silent >= QUIET_LIMIT:
            say("I'll stop listening now. " + BYE)
            return


def main() -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(prog="voiceguide", description="Spoken help for people stuck in TalkBack. Works offline.")
    ap.add_argument("--setup", action="store_true", help="download the speech and matching models once")
    ap.add_argument("--text", action="store_true", help="type instead of talking")
    ap.add_argument("--mic", type=int, help="microphone number, if the default is wrong")
    args = ap.parse_args()

    from .audio import Ears, Voice
    from .matcher import Matcher

    try:
        voice = print if args.text else Voice().say
    except Exception as error:
        print(f"\a[error] This computer has no working voice: {error}", file=sys.stderr)  # nothing can speak, so ring the bell
        return 1
    try:
        matcher = Matcher(download=args.setup)
        if args.setup:
            Ears(download=True)
            voice("Setup is finished. Voice Guide now works without internet.")
            return 0
        ears = None if args.text else Ears(args.mic)
    except Exception as error:
        print(f"[error] {error}", file=sys.stderr)
        voice("Setup did not finish. Check the internet connection and try again." if args.setup
              else "Voice Guide is not ready. Ask someone to run the setup step once, with internet.")
        return 1

    def typed() -> str:
        try:
            return input("You: ")
        except EOFError:
            return "goodbye"

    try:
        run(Guide(matcher.find), typed if args.text else ears.listen, voice)
    except KeyboardInterrupt:
        voice(BYE)
    except Exception as error:
        print(f"[error] {error}", file=sys.stderr)
        voice("I can't use the microphone. Check that it is connected, then start me again.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
