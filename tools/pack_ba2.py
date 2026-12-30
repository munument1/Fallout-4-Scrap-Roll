# SPDX-License-Identifier: GPL-3.0-only
"""Deterministic Fallout 4 BA2 v1 archives for Scrap Roll.

Both APIs use case-preserving, Data-relative paths with forward slashes.
The verifier accepts this project's GNRL and 2D BC1/BC5 DX10 profiles.
BA2 stores no file digest. Compare the decoded files with the original
input to check content as well as structure, especially for stored audio.
"""
from __future__ import annotations

import io
import struct
import zlib

_HEADER = struct.Struct("<4sI4sIQ")
_GENERAL = struct.Struct("<I4sIIQIII")
_TEXTURE = struct.Struct("<I4sIBBHHHBBH")
_CHUNK = struct.Struct("<QIIHHI")
_LENGTH = struct.Struct("<H")
_DDS = struct.Struct("<4s7I44xII4s20xI16x5I")
_MARKER = 0xBAADF00D
_AUDIO = (b"wav\0", b"xwm\0", b"fuz\0")

# Bound both the directory and the output before decompressing any data.
_MAX_FILES = 65535
_MAX_MEMBER = 128 << 20
_MAX_TOTAL = 1024 << 20
_DEVICES = {"con", "prn", "aux", "nul", *(f"{s}{i}" for s in ("com", "lpt") for i in range(1, 10))}


def _crc(data):
    # The engine starts the CRC register at zero and skips the final inversion.
    return zlib.crc32(data, 0xFFFFFFFF) ^ 0xFFFFFFFF


def _name(path, textures, seen):
    if not isinstance(path, str) or not path.isascii() or not 1 <= len(path) < 260:
        raise ValueError("Expected a short ASCII Data-relative path")
    if any(not ch.isprintable() or ch in '\\:"*?<>|' for ch in path):
        raise ValueError(f"Invalid archive path {path!r}")
    for part in path.lower().split("/"):
        if (not part or part.endswith((" ", ".")) or
                part.partition(".")[0].rstrip() in _DEVICES):
            raise ValueError(f"Unsafe archive path {path!r}")
    name = path.replace("/", "\\").encode("ascii")
    directory, _, leaf = name.lower().rpartition(b"\\")
    stem, _, ext = leaf.rpartition(b".")
    if not stem or not ext or (ext == b"dds") != textures:
        raise ValueError(f"Wrong archive type or missing filename extension for {path!r}")
    key = _crc(stem), ext[:4].ljust(4, b"\0"), _crc(directory)
    if key in seen:
        raise ValueError(f"Duplicate path or BA2 lookup collision for {path!r}")
    seen.add(key)
    return name, key


def _layout(w, h, levels, fmt):
    """Return the canonical DDS header and inclusive BA2 mip ranges."""
    if not (0 < w <= 8192 and 0 < h <= 8192 and
            levels == max(w, h).bit_length() and fmt in (71, 83)):
        raise ValueError("Expected a complete 2D BC1 or BC5 mip chain")
    block = 8 if fmt == 71 else 16
    sizes = [max(1, ((w >> i) + 3) // 4) * max(1, ((h >> i) + 3) // 4) * block
             for i in range(levels)]
    header = _DDS.pack(b"DDS ", 124, 0xA1007, h, w, sizes[0], 0, levels,
                       32, 4, b"DX10", 0x401008, fmt, 3, 0, 1, 0)
    # Separate at most three large levels. The fourth chunk holds the tail.
    chunks = []
    i = 0
    while i < 3 and (w >> i) * (h >> i) >= 512 * 512:
        chunks.append((i, i, sizes[i]))
        i += 1
    chunks.append((i, levels - 1, sum(sizes[i:])))
    return header, chunks


def _dds(data, path):
    if len(data) < _DDS.size:
        raise ValueError(f"Truncated DDS header in {path}")
    h, w, _, _, levels = struct.unpack_from("<5I", data, 12)
    fmt, = struct.unpack_from("<I", data, 128)
    header, chunks = _layout(w, h, levels, fmt)
    if not data.startswith(header) or len(data) != len(header) + sum(c[2] for c in chunks):
        raise ValueError(f"Noncanonical DDS header or mip chain length in {path}")
    return (h, w, levels, fmt), chunks


def _format(textures, count):
    if type(textures) is not bool or not 1 <= count <= _MAX_FILES:
        raise ValueError("Invalid BA2 profile or entry count")
    return (b"DX10", _TEXTURE) if textures else (b"GNRL", _GENERAL)


def _budget(total, size):
    if not 0 < size <= _MAX_MEMBER or total + size > _MAX_TOTAL:
        raise ValueError("Invalid or excessive BA2 output size")
    return total + size


def encode(files: dict[str, bytes], *, textures: bool) -> bytes:
    """Build one archive. The order of the input dictionary is immaterial."""
    if not isinstance(files, dict):
        raise ValueError("Expected a dictionary of archive members")
    kind, record = _format(textures, len(files))
    data_start = _HEADER.size + len(files) * record.size
    seen, rows, total = set(), [], 0
    for path, data in files.items():
        name, key = _name(path, textures, seen)
        if not isinstance(data, bytes):
            raise ValueError(f"Expected bytes for {path}")
        total = _budget(total, len(data))
        props, chunks = _dds(data, path) if textures else ((), ())
        data_start += len(chunks) * _CHUNK.size
        rows.append((name, key, data, props, chunks))

    out = io.BytesIO()
    out.seek(data_start)
    directory = bytearray()
    rows.sort(key=lambda row: row[0].lower())
    for _, key, data, props, chunks in rows:
        if textures:
            directory += record.pack(*key, 0, len(chunks), _CHUNK.size, *props, 0x800)
            view = memoryview(data)
            pos = _DDS.size
            for first, last, size in chunks:
                packed = zlib.compress(view[pos:pos + size], 6)
                directory += _CHUNK.pack(out.tell(), len(packed), size, first, last, _MARKER)
                out.write(packed)
                pos += size
        else:
            # Streamed sound must stay seekable in the BA2.
            packed = data if key[1] in _AUDIO else zlib.compress(data, 3)
            stored = len(packed) >= len(data)
            directory += record.pack(*key, 0x100100, out.tell(), 0 if stored else len(packed),
                                     len(data), _MARKER)
            out.write(data if stored else packed)
    table = out.tell()
    for name, *_ in rows:
        out.write(_LENGTH.pack(len(name)))
        out.write(name)
    out.seek(0)
    out.write(_HEADER.pack(b"BTDX", 1, kind, len(rows), table))
    out.write(directory)
    return out.getvalue()


def _inflate(view, size):
    stream = zlib.decompressobj()
    try:
        data = stream.decompress(view, size + 1)
    except zlib.error as exc:
        raise ValueError("Invalid BA2 zlib stream") from exc
    if len(data) != size or not stream.eof or stream.unused_data or stream.unconsumed_tail:
        raise ValueError("BA2 compressed payload length mismatch")
    return data


def decode(blob: bytes, *, textures: bool) -> dict[str, bytes]:
    """Check the complete directory and all data boundaries before extraction."""
    if not isinstance(blob, bytes) or len(blob) < _HEADER.size:
        raise ValueError("Missing BA2 header")
    magic, version, actual, count, table = _HEADER.unpack_from(blob)
    kind, record = _format(textures, count)
    if magic != b"BTDX" or version != 1 or actual != kind:
        raise ValueError("Unexpected BA2 magic, version or type")
    pos = _HEADER.size
    if not pos + record.size * count <= table <= len(blob) - count * 3:
        raise ValueError("Invalid BA2 name table offset")

    seen, entries, total = set(), [], 0
    name_pos = table
    data_start = data_end = None
    for _ in range(count):
        if name_pos + _LENGTH.size > len(blob):
            raise ValueError("Truncated BA2 name length")
        length, = _LENGTH.unpack_from(blob, name_pos)
        name_pos += _LENGTH.size
        raw = blob[name_pos:name_pos + length]
        path = raw.decode("ascii").replace("\\", "/")
        name, key = _name(path, textures, seen)
        name_pos += length
        if raw != name or pos + record.size > table:
            raise ValueError("Invalid BA2 filename or index boundary")
        row = record.unpack_from(blob, pos)
        pos += record.size
        if row[:3] != key:
            raise ValueError(f"BA2 path hash or extension mismatch for {path}")

        if textures:
            flags, n, stride, h, w, levels, fmt, tile = row[3:]
            header, expected = _layout(w, h, levels, fmt)
            if (flags, n, stride, tile) != (0, len(expected), _CHUNK.size, 0x800):
                raise ValueError(f"Invalid DX10 flags or chunk count for {path}")
            if pos + n * stride > table:
                raise ValueError("Truncated DX10 chunk directory")
            blocks = []
            for first, last, size in expected:
                offset, packed, extent, lo, hi, marker = _CHUNK.unpack_from(blob, pos)
                pos += stride
                if (lo, hi, extent, marker) != (first, last, size, _MARKER):
                    raise ValueError(f"Invalid mip boundaries or chunk marker for {path}")
                blocks.append((offset, packed, size))
        else:
            flags, offset, packed, size, marker = row[3:]
            if flags != 0x100100 or marker != _MARKER or (packed and key[1] in _AUDIO):
                raise ValueError(f"Invalid GNRL flags, marker or compressed audio for {path}")
            header = b""
            blocks = [(offset, packed, size)]
        total = _budget(total, len(header) + sum(b[2] for b in blocks))
        for offset, packed, size in blocks:
            if data_start is None:
                data_start = data_end = offset
            if offset != data_end or offset + (packed or size) > table:
                raise ValueError(f"Gap, overlap or invalid BA2 extent for {path}")
            data_end = offset + (packed or size)
        entries.append((path, header, blocks))
    if name_pos != len(blob) or data_start != pos or data_end != table:
        raise ValueError("BA2 index, payload or name table has the wrong length")

    files = {}
    view = memoryview(blob)
    for path, header, blocks in entries:
        parts = [header] if header else []
        for offset, packed, size in blocks:
            source = view[offset:offset + (packed or size)]
            parts.append(_inflate(source, size) if packed else bytes(source))
        files[path] = b"".join(parts)
    return files
