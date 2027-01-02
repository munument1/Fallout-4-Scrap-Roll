"""Wave to xwm, the music format of the game, without the old DirectX tool. Windows encodes, this file repacks.
python tools/xwm.py <folder with .wav> <folder for .xwm>"""
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

AUDIO = bytes.fromhex("409e69f84d5bcf11a8fd00805f5c442b")       # the audio stream in the header of a Windows Media file
DATA = bytes.fromhex("3626b2758e66cf11a6d900aa0062ce6c")
FILE = bytes.fromhex("a1dcab8c47a9cf118ee400c00c205365")


def packets(b):
    """The format and the whole audio packets of a Windows Media file with one stream."""
    fmt = struct.unpack_from("<HHIIHH", b, b.index(AUDIO) + 54); block = fmt[4]
    at = b.index(DATA); count, = struct.unpack_from("<Q", b, at + 40); size, = struct.unpack_from("<I", b, b.index(FILE) + 92)
    whole, open_ = [], {}
    for n in range(count):
        p = q = at + 50 + n*size
        if b[q] & 0x80: q += 1 + (b[q] & 15)
        flags, prop = b[q], b[q + 1]; q += 2

        def number(kind):
            nonlocal q
            k = (0, 1, 2, 4)[kind & 3]; v = int.from_bytes(b[q:q + k], "little"); q += k; return v
        length = number(flags >> 5); number(flags >> 1); padding = number(flags >> 3); q += 6
        rounds, kind = 1, None
        if flags & 1: rounds, kind = b[q] & 63, b[q] >> 6; q += 1
        end = p + (length or size) - padding
        for _ in range(rounds):
            q += 1; thing = number(prop >> 4); offset = number(prop >> 2); replicated = number(prop)
            assert replicated != 1, "compressed payloads are not expected"
            q += replicated; long = end - q if kind is None else number(kind)
            if offset == 0: open_[thing] = bytearray(); whole.append(open_[thing])
            open_[thing] += b[q:q + long]; q += long
    return fmt, b"".join(whole)


def xwm(wma):
    (tag, channels, rate, per_second, block, bits), raw = packets(wma)
    assert tag == 0x161 and len(raw) % block == 0, (hex(tag), len(raw), block)
    total, table = 0, []
    for n in range(len(raw)//block):                                         # each packet says how many frames end in it
        total += max(0, (raw[n*block] & 15) - (n == 0))*2048*channels*2; table.append(total)
    per_second = min((4000, 6000, 8000, 12000, 16000, 20000, 24000), key=lambda v: abs(v - per_second))      # the sound system takes only these

    def part(name, body): return name + struct.pack("<I", len(body)) + body + b"\0"*(len(body) % 2)
    body = b"XWMA" + part(b"fmt ", struct.pack("<HHIIHHH", tag, channels, rate, per_second, block, 16, 0)) + part(b"dpds", struct.pack(f"<{len(table)}I", *table)) + part(b"data", raw)
    return part(b"RIFF", body), total/(rate*channels*2)


if __name__ == "__main__":
    source, target = (Path(p).resolve() for p in sys.argv[1:3]); target.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        waves = sorted(source.glob("*.wav")); pairs = [str(p) for w in waves for p in (w, Path(tmp)/(w.stem + ".wma"))]
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(Path(__file__).with_name("wma.ps1")), *pairs], check=True)
        for w in waves:
            out, length = xwm((Path(tmp)/(w.stem + ".wma")).read_bytes()); (target/(w.stem + ".xwm")).write_bytes(out)
            print(f"{w.stem}: {w.stat().st_size >> 10} KB to {len(out) >> 10} KB, {length:.2f} s")
