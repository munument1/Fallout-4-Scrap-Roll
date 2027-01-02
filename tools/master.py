"""Brings the recordings to one loudness and cuts silence off the ends, before tools/xwm.py packs them.
python tools/master.py <folder with .wav> <folder for .wav> [effects]"""
import sys
import wave
from pathlib import Path

import numpy as np

SONG, EFFECT = -17.7, -14.                # dB: the whole song, the loudest quarter second of an effect


def level(x): return 20*np.log10(np.sqrt((x**2).mean()) + 1e-9)


def master(x, rate, effect):
    loud = np.nonzero(np.abs(x).max(1) > .004)[0]; x = x[max(0, loud[0] - rate//100):min(len(x), loud[-1] + rate//(4 if effect else 2))].copy()
    n = min(len(x), rate//50); x[-n:] *= np.linspace(1, 0, n)[:, None]
    q = rate//4; now = max(level(x[i:i + q]) for i in range(0, max(1, len(x) - q//2), q//2)) if effect else level(x)
    x *= 10**(((EFFECT if effect else SONG) - now)/20)
    over = np.abs(x) > .7                   # only the highest peaks are rounded off, so nothing clips
    x[over] = np.sign(x[over])*(.7 + .25*np.tanh((np.abs(x[over]) - .7)/.25)); return x


if __name__ == "__main__":
    source, target = map(Path, sys.argv[1:3]); effect = "effects" in sys.argv[3:]; target.mkdir(parents=True, exist_ok=True)
    for p in sorted(source.glob("*.wav")):
        with wave.open(str(p)) as w:
            rate, ch = w.getframerate(), w.getnchannels(); assert w.getsampwidth() == 2
            x = np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, ch)/32768
        if ch == 1: x = np.repeat(x, 2, 1)
        y = master(x, rate, effect)
        with wave.open(str(target/p.name), "wb") as w:
            w.setnchannels(2); w.setsampwidth(2); w.setframerate(rate); w.writeframes(np.round(y*32767).astype("<i2").tobytes())
        print(f"{p.stem}: {len(x)/rate:.2f} to {len(y)/rate:.2f} s, {level(x):.1f} to {level(y):.1f} dB, peak {np.abs(y).max():.2f}")
