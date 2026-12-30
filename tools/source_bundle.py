"""Package the stand-alone Scrap Roll sources without opening an installed game.

Run python -I -B -S tools/source_bundle.py. Use --check for a read-only comparison.
"""
from __future__ import annotations

import argparse
import ast
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import struct
import sys
import tempfile
import zipfile
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "tools"))
try:
    import release
finally:
    del sys.path[0]

NAME = f"ScrapRoll-{release.VERSION}-Source.zip"
DIGEST = NAME + ".sha256"
# Never glob the worktree. The game, mutable build results, personal QA files,
# experiments and local renderer fixtures are not inputs to this archive.
SOURCE = {
    *release.GUIDES, *release.BUILDER, "docs/BUILD.md", "build_all.py", "art/PROVENANCE.md", "art/boston-land.json", "art/earth-land.json",
    *(f"audio/{name}.{ext}" for name,_ in release.TRACKS for ext in ("mp3","wav")), "extensions/test_extensions.py",
    "wear/costume.py", "wear/fit_live.py", "pose/build_pose.py", "pose/pack.py", "pose/verify_pose.py",
    "tools/street_props.py", "tools/street_ids.json",
    "travel/arcade_targets.json", "travel/regions.json", "travel/regions.example.json", "travel/ScrapRollTravel.psc", "travel/ScrapRollArcade.psc.in",
    "travel/ScrapRollRoutes.psc.in", "travel/ScrapRollRoutes.psc", "travel/yard/build_yard.py",
    "travel/yard/inspect_yard.py", "travel/yard/scale_cells.py", "art/bark_s.png",
    "art/harbor/prompts.json", "art/shell/prompts.json",
    *(f"art/shell/{k}_h.png" for k in ("junk","yard","block","scales")),
    *(f"art/shell/scales_{k}.png" for k in "dns"),
    *(f"art/harbor/{a}.png" for a in ("Masonry","Tower","Coast","Paving","Industry","Wharf",
        "Enamel","Vacant","Upland","Lowland","Normal","Specular","FacadesNormal","FacadesSpecular",
        "TerrainNormal","TerrainSpecular","Estuary","EstuaryNormal","EstuarySpecular",
        "Streetbed","StreetbedNormal","StreetbedSpecular",
        "Outcrop","OutcropNormal","OutcropSpecular")),
    *(f"art/{a}_{k}.png" for a in ("block", "green", "gym", "junk", "roll", "yard") for k in "dns"),
    *(f"papyrus/ScrapRoll{a}.psc" for a in ("Run", "Data", "Drive", "Motion", "Hud", "Labels", "Lod")),
    *(f"travel/{a}.py" for a in ("build", "build_arcade", "build_routes", "routes", "survey", "verify_routes")),
    *(f"tools/harbor_{a}.py" for a in ("accents","blend","blocks","buildings","city","coast","ground","landmarks","lots",
        "materials","mesh","native","pin_detail","pin_relief","roads","skin","towers","traffic","woods")),
    *(f"tools/{a}.py" for a in ("pile","shell_objects","shell_streets","dlc_boards","dlc_terrain","dlc_landmarks","dlc_ground","world_zones",
                                "commonwealth_terrain","commonwealth_survey","lot_titles","arcade", "ba2", "merge_plugin", "pack_ba2", "board_city", "board_relief", "board_earth", "boards", "boston_scale", "districts", "street_tiles", "terrain_tiles", "districts_qa", "hatstand", "catalog", "controls_art", "esm", "geometry", "kit", "materials", "models",
                                "models_preview", "models_qa", "nif", "objects", "pap", "pex", "plain", "polar",
                                "quiet", "regions", "release", "shutters", "source_bundle", "trees")),
    *(f"test/{a}.py" for a in ("test_dlc_terrain", "test_dlc_landmarks", "test_world_zones", "test_shell_streets", "test_shell_objects", "test_facade_shading",
                               "district_labels", "hud_units", "mechanics", "motion", "static_pickups", "test_catalog_cli", "test_merge_plugin", "test_pack_ba2", "test_release",
                               "test_source_bundle", "test_regions", "test_harbor_catalog", "test_harbor_survey", "test_lod_tables", "test_lot_grid", "test_ground_scale", "test_ground_edges", "test_pin_detail", "test_pin_relief", "test_pin_assets", "test_drive_pex", "ground_anchors", "ground_reference", "yard_lots", "verify_atlas")),
}
SHARED = {
    **{f"art/shared/{name}": "american-roads" for name in
       ("new_site_d.png", "new_site_n.png", "new_site_s.png", "prompts.json")},
    **{f"art/shared/bark_{kind}.{suffix}": "tulou" for kind in "dn" for suffix in ("png", "txt")},
}
PRIVATE = re.compile(rb"(?i)[a-z]:[\\/]+Users[\\/]|Documents[\\/]+Codex[\\/]|AppData[\\/]+(?:Local|Roaming)[\\/]"
                     rb"|OneDrive[\\/]+Desktop[\\/]|(?:sandbox:|file://)/|BEGIN [A-Z ]*PRIVATE KEY")
require = release.require


def source_paths(root):
    """An extracted source tree always prefers its own retained shared originals."""
    paths = {key: root / key for key in SOURCE}
    for key, project in SHARED.items():
        local = root / key
        if not local.exists() and not local.is_symlink():
            local = root.parent / project / "src/art" / Path(key).name
        paths[key] = local
    return paths


def portable(key, data):
    # Older checkouts used a private machine-specific fallback if CAPRICA and
    # PATH were both absent. The orchestrator already passes the explicit path.
    if key in ("tools/pap.py", "travel/build.py"):
        data = re.sub(rb'(?:P|Path)\.home\(\)\s*/\s*"[^"\r\n]*/Caprica\.exe"', b'"Caprica.exe"', data)
    require(not PRIVATE.search(data), f"Local profile path or private metadata in {key}")
    return data


def check_png(key, data):
    require(data.startswith(b"\x89PNG\r\n\x1a\n"), f"Invalid PNG {key}")
    pos, pixels = 8, 0
    while pos + 12 <= len(data):
        n, kind = struct.unpack_from(">I4s", data, pos)
        end = pos + 12 + n
        require(end <= len(data) and zlib.crc32(memoryview(data)[pos+4:end-4]) ==
                struct.unpack_from(">I", data, end-4)[0], f"Damaged PNG chunk in {key}")
        if kind == b"IDAT":
            pixels += n
        if kind == b"IEND":
            require(not n and end == len(data) and pixels > 0, f"Unexpected PNG data in {key}")
            return
        pos = end
    raise release.InvalidBuild(f"Truncated PNG {key}")


def verify_inputs(files):
    """Validate build entry points, Python imports, artwork hashes and audio media."""
    require(set(files) == SOURCE | SHARED.keys(), "Source member list is incomplete or unexpected")
    modules = {Path(k).stem for k in files if k.endswith(".py")} | {"extensions", "PIL", "numpy"}
    for key, data in files.items():
        release.canonical(key)
        if key.endswith(".png"):
            check_png(key, data)
        elif key.endswith(".py"):
            tree = ast.parse(data, filename=key)
            compile(tree, key, "exec")
            for item in ast.walk(tree):
                if isinstance(item, ast.Import):
                    imports = [part.name for part in item.names]
                elif isinstance(item, ast.ImportFrom):
                    imports = [item.module] if item.module else []
                else:
                    imports = []
                for name in imports:
                    top = name.split(".", 1)[0]
                    require(top in sys.stdlib_module_names or top in modules, f"Missing import {name} in {key}")
                if key == "build_all.py" and isinstance(item, ast.Constant) and isinstance(item.value, str):
                    if item.value.endswith(".py"):
                        require(item.value in files, f"Missing build step {item.value}")
        elif key.endswith(".json"):
            json.loads(data)
        elif not key.startswith("audio/"):
            data.decode("utf8")
    artwork=json.loads(files["art/harbor/prompts.json"])
    require(len(artwork)==25,"Incomplete harbor artwork record")
    for name, item in artwork.items():
        require(item["file"]==name+".png" and item["prompt"] and
                item["sha256"]==sha256(files["art/harbor/"+name+".png"]).hexdigest(),
                f"Harbor provenance mismatch for {name}")
    shell=json.loads(files["art/shell/prompts.json"])
    require({r["file"] for r in shell}=={p.split("/")[-1] for p in files if p.startswith("art/shell/") and p.endswith(".png")} and len(shell)==7,"Incomplete shell art")
    for row in shell:
        path="art/shell/"+row["file"]
        require(row["tool"]=="OpenAI ImageGen" and row["prompt"] and
                (not row["input"] or "art/"+row["input"] in files) and
                row["sha256"]==sha256(files[path]).hexdigest(),f"Wrong shell source {path}")
    prompts = json.loads(files["art/shared/prompts.json"])
    for kind in "dns":
        row = prompts[kind]
        key = f"art/shared/new_site_{kind}.png"
        require(row["image"] == Path(key).name and sha256(files[key]).hexdigest() == row["sha256"],
                f"Shared source and provenance differ for {key}")
        bark = ("art/" if kind == "s" else "art/shared/") + f"bark_{kind}.png"
        require(sha256(files[bark]).hexdigest().encode() in files["tools/materials.py"],
                f"Shared source hash mismatch for {bark}")
    for name,seconds in release.TRACKS:
        wave = files[f"audio/{name}.wav"]
        require(wave.startswith(b"RIFF") and wave[8:12] == b"WAVE" and
                struct.unpack_from("<I", wave, 4)[0] == len(wave)-8 and len(wave)>=192000*seconds,
                f"Invalid {name} master")
        require(files[f"audio/{name}.mp3"].startswith(b"ID3"), f"Invalid listening copy for {name}")


def gather(root=ROOT):
    files = {key: portable(key, release.read(path)) for key, path in source_paths(root).items()}
    verify_inputs(files)
    return files


def checksum(folder):
    return f"{sha256(release.read(folder / NAME)).hexdigest()}  {NAME}\n".encode("ascii")


def verify(folder, files):
    release.check_zip(folder / NAME, files)
    require(release.read(folder / DIGEST) == checksum(folder), "Source checksum mismatch")


def destination(folder):
    out = release.destination(folder, False)
    require(not out.is_relative_to(ROOT / "dist"), "Keep source snapshots out of dist")
    for name in (NAME, DIGEST):
        path = out / name
        if path.exists() or path.is_symlink():
            require(release.simple(path), f"Refusing linked output {path}")
    return out


def publish(folder, files):
    """Do not replace the previous archive until the new one has passed readback."""
    out = destination(folder)
    out.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=out, prefix=".source-") as tmp:
        stage = Path(tmp)
        release.write_zip(stage / NAME, files)
        (stage / DIGEST).write_bytes(checksum(stage))
        verify(stage, files)
        old_zip = out / NAME
        backup = stage / "previous.zip"
        if old_zip.exists():
            backup.write_bytes(release.read(old_zip))
        os.replace(stage / NAME, old_zip)
        try:
            os.replace(stage / DIGEST, out / DIGEST)
        except BaseException:
            if backup.exists():
                os.replace(backup, old_zip)
            else:
                old_zip.unlink()
            raise
    verify(out, files)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, default=Path("build/verification"), help="Destination directory relative to project root.")
    cli.add_argument("--check", action="store_true", help="Check existing files without publishing.")
    args = cli.parse_args()
    try:
        folder = destination(args.out)
        files = gather()
        if args.check:
            verify(folder, files)
        else:
            publish(folder, files)
        print(f"Verified {len(files)} source files, {(folder / NAME).stat().st_size:,} bytes")
        print(checksum(folder).decode("ascii"), end="")
    except (OSError, ValueError, KeyError, struct.error, SyntaxError, zipfile.BadZipFile) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
