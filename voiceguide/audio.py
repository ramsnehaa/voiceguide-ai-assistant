"""Microphone, speech recognition and voice. Everything runs on this computer; no audio is saved or sent."""
import shutil
import subprocess
import sys

import numpy as np

RATE = 16000
FRAME = RATE * 30 // 1000  # 30 ms
WHISPER = "base.en"


class Endpointer:
    """Decides when the user has finished, from loudness compared with the room just before the beep.

    Feed 30 ms frames; push() returns True when it is time to stop recording.
    """

    def __init__(self, room: float, quiet_s: float = 0.9, start_s: float = 8.0, max_s: float = 15.0):
        self.room = max(room, 1e-4)
        self.quiet_s, self.start_s, self.max_s = quiet_s, start_s, max_s
        self.level = self.peak = self.time = self.quiet = 0.0
        self.loud = 0
        self.started = False

    def push(self, frame: np.ndarray) -> bool:
        dt = len(frame) / RATE
        self.time += dt
        rms = float(np.sqrt(np.mean(np.square(frame, dtype=np.float64))))
        self.level += (rms - self.level) * min(1.0, dt / 0.09)  # smooth over about 90 ms
        if not self.started:
            self.loud = self.loud + 1 if self.level > max(self.room * 1.7, 0.004) else 0
            self.started = self.loud >= 3
            self.peak = self.level
            return self.time >= self.start_s and not self.started
        self.peak = max(self.peak, self.level)
        # "Quiet" sits between the room and the user's own loudness, so it works in a noisy room too.
        quiet_line = max(self.room * 1.35, self.room + 0.12 * (self.peak - self.room))
        self.quiet = self.quiet + dt if self.level < quiet_line else 0.0
        return self.quiet >= self.quiet_s or self.time >= self.max_s


def room_level(audio: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.square(audio, dtype=np.float64)))) if len(audio) else 0.0


class Ears:
    def __init__(self, mic: int | None = None, download: bool = False):
        import sounddevice
        from faster_whisper import WhisperModel

        self._sd, self._mic = sounddevice, mic
        self._whisper = WhisperModel(WHISPER, device="cpu", compute_type="int8", local_files_only=not download)

    def record(self) -> np.ndarray:
        """Listen to the room, beep, then record until the user stops. Empty when nobody spoke."""
        with self._sd.InputStream(samplerate=RATE, channels=1, dtype="float32", device=self._mic, blocksize=FRAME) as mic:
            read = lambda n: mic.read(n)[0][:, 0]
            read(RATE // 5)  # some microphones start with a click
            room = room_level(read(RATE * 2 // 5))
            self.beep()
            if mic.read_available:
                read(mic.read_available)  # drop our own beep
            end, frames = Endpointer(room), []
            while True:
                frames.append(read(FRAME).copy())
                if end.push(frames[-1]):
                    return np.concatenate(frames) if end.started else np.zeros(0, "float32")

    def beep(self) -> None:
        t = np.arange(int(RATE * 0.15)) / RATE
        self._sd.play((0.25 * np.sin(2 * np.pi * 880 * t) * np.hanning(len(t))).astype("float32"), RATE)
        self._sd.wait()

    def transcribe(self, audio: np.ndarray) -> str:
        if not len(audio):
            return ""
        parts, _ = self._whisper.transcribe(audio, language="en", beam_size=1, condition_on_previous_text=False, vad_filter=True)
        return " ".join(p.text.strip() for p in parts).strip()

    def listen(self) -> str:
        return self.transcribe(self.record())


class Voice:
    """The computer's own voice, which needs no internet. Speaks one text fully before returning.

    pyttsx3 was tried first: on Windows it spoke only the first sentence of a session and skipped the rest.
    """

    def __init__(self):
        if sys.platform == "win32":
            import comtypes.client

            self._speak = comtypes.client.CreateObject("SAPI.SpVoice").Speak
            return
        for command in (["say"], ["espeak-ng"], ["espeak"], ["spd-say", "--wait"]):
            if shutil.which(command[0]):
                self._speak = lambda text: subprocess.run([*command, text], check=True)
                return
        raise RuntimeError("no offline voice found; on Linux install espeak-ng")

    def say(self, text: str) -> None:
        print(f"Voice Guide: {text}", flush=True)
        self._speak(text)
