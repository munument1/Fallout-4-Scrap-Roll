"""Which of our recordings is in a recording of the game? heard.py <recording.wav> <folder with the .wav originals>
Looks for the best shift of each original by the changes of loudness in five bands, so volume, filters and other sounds matter little."""
import sys
import wave
from pathlib import Path

import numpy as np

RATE, STEP = 11025, 220
EDGES = (80, 250, 700, 1600, 3200, 5400)


def read(path):
    with wave.open(str(path)) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, w.getnchannels()).mean(1); r = w.getframerate()
    n = int(len(x)*RATE/r); k = r/RATE
    return np.interp(np.arange(n)*k, np.arange(len(x)), np.convolve(x, np.ones(round(k))/round(k), "same"))


def shape(x):
    n = len(x)//STEP; win = np.hanning(1024); f = np.fft.rfftfreq(1024, 1/RATE); x = np.pad(x, (0, 1024))
    S = np.abs(np.fft.rfft(np.stack([x[i*STEP:i*STEP + 1024]*win for i in range(n)]), axis=1))
    bands = np.stack([np.log1p(S[:, (f >= a) & (f < b)].sum(1)) for a, b in zip(EDGES, EDGES[1:])], 1)
    return np.maximum(0, np.diff(bands, axis=0, prepend=bands[:1]))


def find(part, whole):
    """Best likeness of part anywhere in whole, and where (seconds)."""
    n = len(part); size = 2**int(np.ceil(np.log2(n + len(whole)))); a = part - part.mean(0); total = 0
    for b in range(a.shape[1]): total = total + np.fft.irfft(np.fft.rfft(whole[:, b], size)*np.conj(np.fft.rfft(a[:, b], size)), size)[:max(1, len(whole) - n)]
    power = np.cumsum(np.concatenate([[0], (whole**2).sum(1)])); have = power[n:n + len(total)] - power[:len(total)]
    score = total/np.sqrt(np.maximum(have, 1e-9)*(a**2).sum() + 1e-9); i = int(score.argmax()); return float(score[i]), i*STEP/RATE


if __name__ == "__main__":
    x = read(sys.argv[1]); print(f"level {20*np.log10(np.sqrt((x**2).mean())/32768 + 1e-9):.1f} dB"); game = shape(x); rows = []
    for p in sorted(Path(sys.argv[2]).glob("*.wav")):
        own = shape(read(p)); n = min(len(game), 250); gap = np.zeros((n, own.shape[1])); best = (-1., 0.)
        # five seconds of the recording at a time, and silence around the original: a song may begin or end in the middle of the recording
        for a in range(0, max(1, len(game) - n + 1), n//2):
            score, at = find(game[a:a + n], np.concatenate([gap, own, gap, gap])); best = max(best, (score, a*STEP/RATE - (at - n*STEP/RATE)))
        rows.append((best[0], p.stem, best[1]))
    for score, name, at in sorted(rows)[::-1][:6]: print(f"{name}: likeness {score:.2f}, began at {at:.1f} s")
