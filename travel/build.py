"""Compile ScrapRollTravel against signatures read from this Fallout 4 installation."""
from pathlib import Path
import hashlib
import os
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, os.environ.get("FO4_PEX_TOOLS", str(ROOT / "tools")))
from ba2 import BA2
from pex import Pex

DATA = Path(os.environ.get("FALLOUT4_DATA", r"C:\Program Files (x86)\Steam\steamapps\common\Fallout 4\Data"))
CAPRICA = Path(os.environ.get("CAPRICA") or shutil.which("Caprica.exe") or "Caprica.exe")
NAME = "ScrapRollTravel"
OUTPUT = ROOT / "build/Data/Scripts" / (NAME + ".pex")
API = {
    "ScriptObject": "",
    "Form": "",
    "ObjectReference": "IsDeleted IsDisabled MoveTo SetAngle",
    "Actor": "IsDead IsBleedingOut IsUnconscious GetSitState IsInScene IsInCombat",
    "Game": "GetPlayer GetForm IsMovementControlsEnabled IsVATSPlaybackActive",
}

def declarations(target, api=API):
    archive = BA2(DATA / "Fallout4 - Misc.ba2")
    try:
        for name, funcs in api.items():
            p = Pex(archive.get(f"Scripts/{name}.pex"))
            header = name + (" extends " + p.parent if p.parent else "")
            script = [f"Scriptname {header} Native"]
            for func in funcs.split():
                result, parameters, *_ = p.functions[func]
                args = ", ".join(f"{t} {n}" for n, t in parameters)
                head = result+" " if result.lower() != "none" else ""
                global_flag = " Global" if name in ("Game", "Debug", "Utility") else ""
                script.append(f"{head}Function {func}({args}){global_flag} Native")
            (target / (name + ".psc")).write_text("\n".join(script)+"\n", "utf-8")
    finally:
        archive.f.close()

def clean(data, name=NAME, functions=("Warp",)):
    p = Pex(data)
    assert p.name == name and set(p.functions) == set(functions)
    if "Warp" in p.functions:
        assert [t.lower() for _, t in p.functions["Warp"][1]] == ["int", "float", "float", "float", "bool", "float"]
    assert not p.variables and not p.properties
    off = 16 + sum(2 + len(s.encode()) for s in p.header)
    head = b"".join(struct.pack("<H", len(s)) + s for s in [(name+".psc").encode(), b"Party1Noodle", b"ScrapRoll"])
    out = data[:8] + struct.pack("<Q", 1798416000) + head + data[off:]
    assert Pex(out).functions == p.functions
    return out

def compile_travel():
    if not CAPRICA.is_file():
        raise FileNotFoundError("Set CAPRICA to Caprica.exe")
    with tempfile.TemporaryDirectory(prefix="compile-", dir=HERE) as td:
        cwd = Path(td)
        declarations(cwd)
        (cwd / "flags.flg").write_text("Flag Hidden 0\nFlag Conditional 1\n", "utf-8")
        shutil.copyfile(HERE / (NAME + ".psc"), cwd / (NAME + ".psc"))
        subprocess.run([str(CAPRICA.resolve()), "-g", "fallout4", "-r", "--final", "--enable-debug-info=0",
                        "-f", "flags.flg", "--async-read=0", "--async-write=0", NAME + ".psc"],
                       cwd=cwd, check=True)
        data = clean((cwd / (NAME + ".pex")).read_bytes())
        OUTPUT.parent.mkdir(exist_ok=True, parents=True)
        OUTPUT.write_bytes(data)
    print(NAME, len(data), hashlib.sha256(data).hexdigest())

if __name__ == "__main__":
    compile_travel()
