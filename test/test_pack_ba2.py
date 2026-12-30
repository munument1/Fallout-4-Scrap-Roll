# SPDX-License-Identifier: GPL-3.0-only
"""Offline BA2 regressions. Run python -I -B -S test/test_pack_ba2.py."""
from __future__ import annotations

from pathlib import Path
import struct
import sys
import unittest
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from pack_ba2 import decode, encode


def crc(value):
    """Independent bitwise reference for the archive's zero-initialized CRC."""
    result = 0
    for x in value.lower().encode("ascii"):
        result ^= x
        for _ in range(8):
            result = (result >> 1) ^ (0xEDB88320 if result & 1 else 0)
    return result


def dds(width, height, fmt):
    """Build synthetic BC blocks with a different byte for each mip."""
    w, h = width, height
    block = 8 if fmt == 71 else 16
    levels = []
    while True:
        size = ((w + 3) // 4) * ((h + 3) // 4) * block
        levels.append(bytes([len(levels) + 1]) * size)
        if w == h == 1:
            break
        w, h = max(1, w // 2), max(1, h // 2)
    header = bytearray(148)
    struct.pack_into("<4s5I", header, 0, b"DDS ", 124, 0xA1007, height, width, len(levels[0]))
    struct.pack_into("<I", header, 28, len(levels))
    struct.pack_into("<II4s", header, 76, 32, 4, b"DX10")
    struct.pack_into("<I", header, 108, 0x401008)
    struct.pack_into("<5I", header, 128, fmt, 3, 0, 1, 0)
    return bytes(header) + b"".join(levels), levels


def changed(data, pos, fmt, value):
    buf = bytearray(data)
    struct.pack_into("<" + fmt, buf, pos, value)
    return bytes(buf)


class PackTests(unittest.TestCase):
    def test_general_index_and_storage(self):
        files = {
            "Scripts/Run.PEX": b"repeated" * 700,
            "Meshes/ScrapRoll/Piece.03.NIF": b"mesh",
            "Music/ScrapRoll/Track.wav": b"RIFF" + bytes(20000),
            "Materials/ScrapRoll/Test.BGSM": bytes(range(64)),
            "Interface/Wipe.swf": b"menu",
            "Meshes/Animations/a.hkx": b"pose",
        }
        blob = encode(files, textures=False)
        self.assertEqual(blob, encode(dict(reversed(list(files.items()))), textures=False))
        self.assertEqual(decode(blob, textures=False), files)
        self.assertEqual(crc("Scripts"), 0x40724840)
        magic, version, kind, count, table = struct.unpack_from("<4sI4sIQ", blob)
        self.assertEqual((magic, version, kind, count), (b"BTDX", 1, b"GNRL", len(files)))
        data_at = 24 + 36 * count
        pos = table
        for i in range(count):
            length, = struct.unpack_from("<H", blob, pos)
            path = blob[pos + 2:pos + 2 + length].decode("ascii")
            pos += 2 + length
            self.assertNotIn("/", path)
            directory, leaf = path.rsplit("\\", 1)
            stem, ext = leaf.rsplit(".", 1)
            name_crc, suffix, dir_crc, flags, off, packed, size, marker = struct.unpack_from(
                "<I4sIIQIII", blob, 24 + i * 36)
            self.assertEqual((name_crc, suffix, dir_crc), (
                crc(stem), ext.lower().encode("ascii").ljust(4, b"\0"), crc(directory)))
            self.assertEqual((flags, marker, off), (0x100100, 0xBAADF00D, data_at))
            source = files[path.replace("\\", "/")]
            self.assertEqual(size, len(source))
            if suffix == b"wav\0":
                self.assertEqual(packed, 0)
            if suffix == b"pex\0":
                self.assertGreater(packed, 0)
            data_at += packed or size
            stored = blob[off:data_at]
            self.assertEqual(zlib.decompress(stored) if packed else stored, source)
        self.assertEqual((data_at, pos), (table, len(blob)))

    def test_dx10_streaming_levels(self):
        cases = ((32, 32, 71, 1), (512, 256, 83, 1), (1024, 256, 71, 2),
                 (512, 512, 83, 2), (1024, 1024, 71, 3), (2048, 1024, 83, 3),
                 (4096, 2048, 83, 4))
        for width, height, fmt, count in cases:
            with self.subTest(width=width, height=height, fmt=fmt):
                raw, levels = dds(width, height, fmt)
                files = {"Textures/ScrapRoll/Sample_n.DDS": raw}
                blob = encode(files, textures=True)
                self.assertEqual(decode(blob, textures=True), files)
                kind, entries, table = struct.unpack_from("<4sIQ", blob, 8)
                self.assertEqual((kind, entries), (b"DX10", 1))
                self.assertEqual(struct.unpack_from("<I4sIBBHHHBBH", blob, 24),
                                 (crc("sample_n"), b"dds\0", crc(r"textures\scraproll"),
                                  0, count, 24, height, width, len(levels), fmt, 0x800))
                data_at = 48 + 24 * count
                for i in range(count):
                    off, packed, size, first, last, marker = struct.unpack_from(
                        "<QIIHHI", blob, 48 + i * 24)
                    self.assertEqual((off, first, last, marker),
                                     (data_at, i, len(levels) - 1 if i == count - 1 else i, 0xBAADF00D))
                    group = b"".join(levels[first:last + 1])
                    self.assertEqual(size, len(group))
                    self.assertGreater(packed, 0)
                    self.assertEqual(zlib.decompress(blob[off:off + packed]), group)
                    data_at += packed
                self.assertEqual(data_at, table)

    def test_name_safety_and_routing(self):
        for path in ("", "/root.nif", "../bad.nif", "a/./b.nif", "a//b.nif", "a\\b.nif",
                     "d:/bad.bgsm", "dir/NUL.txt", "dir./a.txt", "a. ", "test\x00.txt",
                     "a\n.txt", "a?.txt", "é.nif", "x" * 260 + ".nif", ".pex", "a.dds"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                encode({path: b"body"}, textures=False)
        for files in ({}, {"a.nif": b""}, {"a.nif": "text"},
                      {"Mesh/A.nif": b"1", "mesh/a.NIF": b"2"},
                      {"a.abcde": b"1", "a.abcdf": b"2"}):
            with self.assertRaises(ValueError):
                encode(files, textures=False)
        with self.assertRaises(ValueError):
            encode({"bad.nif": dds(8, 8, 71)[0]}, textures=True)
        with self.assertRaises(ValueError):
            decode(encode({"a.nif": b"data"}, textures=False), textures=True)

    def test_reject_changed_general_directory(self):
        blob = encode({"Scripts/a.pex": bytes(500), "Scripts/b.pex": b"second"}, textures=False)
        table, = struct.unpack_from("<Q", blob, 16)
        for offset in (0, 4, 8, 12, 16, 24, 28, 32, 36, 40, 48, 52, 56, 76, 84,
                       88, 96, table, table + 2, len(blob) - 1):
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                decode(changed(blob, offset, "B", blob[offset] ^ 1), textures=False)
        for malformed in (blob + b"\0", blob.replace(b"b.pex", b"a.pex"),
                          blob.replace(b"Scripts\\", b"../bad/\\"), changed(blob, 52, "I", 0xFFFFFFFF)):
            with self.assertRaises(ValueError):
                decode(malformed, textures=False)
        for i in range(len(blob)):
            with self.assertRaises(ValueError):
                decode(blob[:i], textures=False)

    def test_reject_inexact_deflate_and_compressed_audio(self):
        blob = encode({"a.txt": bytes(1024)}, textures=False)
        table, = struct.unpack_from("<Q", blob, 16)
        for packed in (blob[60:table] + zlib.compress(b"extra"), blob[60:table - 1],
                       zlib.compress(bytes(1023)), zlib.compress(bytes(1025))):
            doc = changed(blob[:60] + packed + blob[table:], 48, "I", len(packed))
            with self.assertRaises(ValueError):
                decode(changed(doc, 16, "Q", 60 + len(packed)), textures=False)
        with self.assertRaises(ValueError):
            decode(blob.replace(b"txt", b"wav"), textures=False)

    def test_reject_lossy_dds_and_corrupt_chunks(self):
        data = dds(512, 512, 71)[0]
        for offset in (0, 4, 8, 12, 16, 20, 24, 28, 40, 76, 84, 108, 128, 132, 136, 140, 144):
            with self.subTest(dds=offset), self.assertRaises(ValueError):
                encode({"x.dds": changed(data, offset, "B", data[offset] ^ 1)}, textures=True)
        for bad in (data[:100], data[:-1], data + b"extra"):
            with self.assertRaises(ValueError):
                encode({"x.dds": bad}, textures=True)
        blob = encode({"x.dds": data, "y.dds": dds(32, 32, 83)[0]}, textures=True)
        self.assertEqual(decode(blob, textures=True)["x.dds"], data)
        for offset in (36, 37, 38, 40, 42, 44, 45, 46, 48, 56, 60, 64, 66, 68, 72, 80, 84, 88, 90, 92):
            with self.subTest(chunk=offset), self.assertRaises(ValueError):
                decode(changed(blob, offset, "B", blob[offset] ^ 1), textures=True)


if __name__ == "__main__":
    unittest.main()
