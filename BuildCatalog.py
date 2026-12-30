"""Build one matching Scrap Roll Extras + Atlas ZIP for a dedicated MO2 profile."""
from __future__ import annotations

import argparse
import hashlib
import io
import os
from pathlib import Path
import struct
import sys
import tempfile
import zipfile
import zlib

ROOT = Path(__file__).resolve().parent
# The portable kit works even under python -I -S. Keep input folders off sys.path.
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
try:
    from extensions import make_extras
    from extensions.catalog import CatalogError, _roots
    import atlas
finally:
    del sys.path[:2]

BASE = "Fallout4.esm"
DLC = ("DLCRobot.esm", "DLCworkshop01.esm", "DLCCoast.esm",
       "DLCworkshop02.esm", "DLCworkshop03.esm", "DLCNukaWorld.esm")
EXTRAS = make_extras.NAME
ATLAS = "ScrapRollAtlas.esp"
ZIP_NAME = "ScrapRollCatalog.zip"
DEFAULT_OUTPUT = ROOT / "build" / "catalog-cli" / ZIP_NAME
CORE = ROOT / "extensions" / "core_ids.json"


def source_order(roots, plugins, auto_dlc=True):
    """Keep official masters first. Other plugins are always opt-in."""
    found = {p.name.casefold() for root in roots for p in root.iterdir() if p.is_file()}
    if BASE.casefold() not in found:
        raise CatalogError("Include the Data folder containing Fallout4.esm with --data")
    order = [BASE]
    if auto_dlc:
        order.extend(name for name in DLC if name.casefold() in found)
    automatic = {name.casefold() for name in order}
    explicit = set()
    for name in plugins:
        key = name.casefold()
        if key in (EXTRAS.casefold(), ATLAS.casefold()):
            raise CatalogError(f"Generated plugin {name} cannot be a source")
        if key in explicit:
            raise CatalogError(f"Repeated source plugin {name}")
        explicit.add(key)
        if key not in automatic:
            order.append(name)
    return order


def destination(output, roots):
    """Accept a ZIP filename or output directory, with no writes under Data."""
    path = Path(output).expanduser()
    if path.is_dir() or not path.suffix:
        path = path / ZIP_NAME
    if path.suffix.casefold() != ".zip":
        raise CatalogError("Use a .zip filename or a directory for --out")
    if path.is_symlink():
        raise CatalogError("Refusing a linked ZIP destination")
    path = path.resolve()
    if any(root == path or root in path.parents for root in roots):
        raise CatalogError("Choose an output location outside all Data and mod input folders")
    if any((parent / BASE).is_file() for parent in path.parents):
        raise CatalogError("Choose an output location outside the game Data folder")
    if path.exists() and (not path.is_file() or path.stat().st_nlink != 1):
        raise CatalogError("Refusing a linked or non-file ZIP destination")
    return path


def paired_zip(extras_archive, manifest):
    """Build both plugins from one in-memory manifest. Verify before publishing."""
    with zipfile.ZipFile(io.BytesIO(extras_archive)) as archive:
        if archive.namelist() != [EXTRAS]:
            raise CatalogError("Unexpected files in the generated Extras archive")
        extras = archive.read(EXTRAS)
    make_extras.verify(extras, manifest)
    digest = hashlib.sha256(extras).hexdigest()
    if digest != manifest["esp_sha256"] or tuple(atlas.KEYS) != make_extras.MODELS:
        raise CatalogError("Extras and Atlas generator versions do not match")
    visual, report = atlas.make(manifest)
    if (report["matching_catalog"] != digest
            or report["sha256"] != hashlib.sha256(visual).hexdigest()
            or report["rows"] != sum(len(manifest[k]) for k in atlas.KEYS)):
        raise CatalogError("Atlas does not match its Extras catalog")
    if not report["mapped"] or not sum(report["choices"]):
        raise CatalogError("No usable visuals passed Atlas screening. Check your sources and category limits.")
    files = {EXTRAS: extras, ATLAS: visual}
    target = io.BytesIO()
    with zipfile.ZipFile(target, "w") as archive:
        for name, payload in files.items():
            info = zipfile.ZipInfo(name, (2025, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, payload)
    result = target.getvalue()
    with zipfile.ZipFile(io.BytesIO(result)) as archive:
        if archive.namelist() != list(files) or any(archive.read(k) != v for k, v in files.items()):
            raise CatalogError("Final ZIP verification failed")
    return result, report


def publish(path, contents):
    """Keep any previous ZIP intact if a scan or write fails."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".scrap-roll-", suffix=".tmp",
                                         delete=False) as handle:
            tmp = Path(handle.name)
            handle.write(contents)
        os.replace(tmp, path)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def build_catalog(data_dirs, plugins=(), output=DEFAULT_OUTPUT, *, auto_dlc=True, limits=None):
    roots = _roots(data_dirs)
    path = destination(output, roots)
    order = source_order(roots, plugins, auto_dlc)
    if any(value is not None and value < 0 for value in (limits or {}).values()):
        raise CatalogError("Category limits must be nonnegative")
    extras, manifest = make_extras.build(roots, order, catalog=CORE, limits=limits)
    package, report = paired_zip(extras, manifest)
    publish(path, package)
    return path, manifest, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", action="append", required=True, type=Path, metavar="DIR",
                        help="Game Data or mod folder. Repeat in increasing priority.")
    parser.add_argument("--plugin", action="append", default=[], metavar="NAME",
                        help="Additional .esm, .esp or .esl filename. Repeat in load order.")
    parser.add_argument("--no-auto-dlc", action="store_true",
                        help="Use Fallout4.esm and only the plugins explicitly listed.")
    parser.add_argument("--out", "--output", type=Path, default=DEFAULT_OUTPUT, metavar="PATH",
                        help="ZIP filename or directory. Defaults to build/catalog-cli/ScrapRollCatalog.zip.")
    for category in make_extras.MODELS:
        parser.add_argument("--max-" + category, type=int, metavar="N",
                            help=f"Keep at most N {category} rows. Zero omits this category.")
    args = parser.parse_args()
    limits = {name: getattr(args, "max_" + name) for name in make_extras.MODELS}
    try:
        print("Scanning installed plugins and checking placed references...", flush=True)
        path, manifest, report = build_catalog(args.data, args.plugin, args.out,
                                              auto_dlc=not args.no_auto_dlc, limits=limits)
    except (OSError, ValueError, KeyError, struct.error, zlib.error, zipfile.BadZipFile) as exc:
        parser.error(str(exc))
    print("Scanned", ", ".join(manifest["selected"]))
    print("Extras masters", ", ".join(manifest["masters"]))
    print("Catalog rows", report["rows"], " | Mapped visuals", report["mapped"],
          " | Distinct course models", sum(report["choices"]))
    if any(manifest["truncated"].values()):
        print("Rows omitted by category limits", manifest["truncated"])
    print("Created", path)
    print("Install this one ZIP in MO2. Load ScrapRollExtras.esp before ScrapRollAtlas.esp.")


if __name__ == "__main__":
    main()
