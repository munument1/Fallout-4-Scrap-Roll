"""Writes the mod's own models and ball skins where Blender can read them: python -B film/assets.py"""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"tools"), str(ROOT/"collector")]
import models
import skins

OUT = ROOT/"build/film/assets"
WANTED = ("Helmet", "Worker", "WorkerB", "Walker", "Car", "House", "Tower", "Lamp", "Mole", "Roach", "Skyline")

if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name in WANTED:
        m = models.GENERATORS[name](); data = {}
        for part, faces in m.parts.items():
            data[part + "_n"] = np.array([len(p) for p, _, _ in faces]); data[part + "_p"] = np.concatenate([p for p, _, _ in faces]).astype("f4")
        np.savez(OUT/f"{name}.npz", **data)
    skins.picture("roll_d").crop((0, 0, 627, 627)).save(OUT/"Plain.png")
    for key, draw in skins.PICTURES.items(): draw().save(OUT/f"{key}.png")
    print("written to", OUT)
