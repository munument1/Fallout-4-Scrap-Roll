"""Rebuild and check the Windows release in a standalone source checkout."""
from __future__ import annotations
from pathlib import Path
import argparse
import os
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parent
MASTERS=["Fallout4.esm","DLCRobot.esm","DLCworkshop01.esm","DLCCoast.esm",
         "DLCworkshop02.esm","DLCworkshop03.esm","DLCNukaWorld.esm"]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data",default=os.environ.get("FALLOUT4_DATA",r"C:\Program Files (x86)\Steam\steamapps\common\Fallout 4\Data"),type=Path)
    parser.add_argument("--f4se-scripts",default=os.environ.get("F4SE_SCRIPTS"),type=Path)
    parser.add_argument("--caprica",default=os.environ.get("CAPRICA") or shutil.which("Caprica.exe"))
    parser.add_argument("--verify-only",action="store_true",help="Validate the existing build without generating packages")
    opts=parser.parse_args()
    if not __debug__:raise SystemExit("Run without -O. Verification assertions are required.")
    base=opts.data.resolve(strict=True)
    if ROOT.is_relative_to(base) or base.is_relative_to(ROOT):
        raise SystemExit("Keep this project and the game Data folder separate.")
    for key in MASTERS:
        if not (base/key).is_file():raise SystemExit(f"Missing build input {base/key}")
    env=dict(os.environ,FALLOUT4_DATA=str(base),PYTHONDONTWRITEBYTECODE="1",PYTHONUTF8="1")
    scripts=(opts.f4se_scripts or base/"Scripts").resolve()
    env["F4SE_SCRIPTS"]=str(scripts)
    if not opts.verify_only:
        if not opts.caprica or not Path(opts.caprica).is_file():raise SystemExit("Pass --caprica with the path of Caprica.exe")
        env["CAPRICA"]=str(Path(opts.caprica).resolve(strict=True))
        if not (scripts/"ScriptObject.pex").is_file():raise SystemExit("Pass --f4se-scripts with the directory containing ScriptObject.pex")
    def step(tool,*args):
        print(f"\nRunning {tool}", flush=True)
        subprocess.run([sys.executable,"-X","utf8","-B",str(ROOT/tool),*map(str,args)],check=True,env=env,cwd=ROOT)
    if not opts.verify_only:
        (ROOT/"qa").mkdir(exist_ok=True)
        for tool in ("tools/materials.py","tools/models.py","tools/models_qa.py","tools/trees.py","tools/boston_scale.py","tools/districts.py","tools/boards.py","tools/pile.py","tools/shutters.py","tools/controls_art.py","tools/plain.py",
                     "tools/catalog.py","tools/quiet.py","wear/costume.py","pose/build_pose.py",
                     "travel/build.py","travel/build_arcade.py","travel/yard/build_yard.py","travel/build_routes.py"):
            step(tool)
        step("extensions/make_extras.py","--data",base,*(arg for name in MASTERS for arg in ("--plugin",name)),"--out","extensions/display")
        step("tools/atlas.py","--source","extensions/display","--output","build/Expanded")
        step("tools/arcade.py")
        for file in ("ScrapRollExtras.esp","ScrapRollAtlas.esp"):
            src=ROOT/"build/Expanded"/file
            dest=ROOT/"build/Arcade"/file
            if dest.is_symlink() or (dest.exists() and dest.stat().st_nlink!=1):
                raise SystemExit(f"Refusing linked destination {dest}")
            shutil.copyfile(src,dest)
    step("test/test_regions.py",*(() if opts.verify_only else ("--compile-fixtures",)))
    for check in ("test/test_harbor_survey.py","test/test_harbor_catalog.py","test/test_lod_tables.py","test/test_ground_scale.py","test/test_ground_edges.py","test/test_pin_detail.py","test/test_pin_relief.py","test/yard_lots.py"):
        step(check)
    for check in ("test/test_shell_objects.py","test/test_shell_streets.py"):
        step(check)
    step("test/test_dlc_terrain.py","--local")
    step("test/test_dlc_landmarks.py","--installed")
    step("test/test_world_zones.py","--local")
    step("test/test_facade_shading.py","--require-receive")
    step("test/test_pin_assets.py","--staged")
    step("test/ground_anchors.py","--max-gap",".01","--max-sink",".01","--max-size-diff",".01")
    step("tools/lot_titles.py","--check")
    step("test/test_lot_grid.py","--boards","qa/boards.json","--pex","build/Arcade/Scripts/ScrapRollLots.pex")
    step("tools/boston_scale.py","--check")
    step("tools/quiet.py","--check")
    step("test/hud_units.py","--pex","build/Arcade/Scripts/ScrapRollHud.pex")
    step("test/district_labels.py","--pex","build/Arcade/Scripts/ScrapRollLabels.pex")
    for tool in ("wear/fit_live.py","pose/verify_pose.py","travel/verify_routes.py","test/mechanics.py","test/test_drive_pex.py","test/motion.py","test/static_pickups.py","test/verify_atlas.py"):
        step(tool)
    if not opts.verify_only:step("tools/release.py")
    step("tools/release.py","--check")
    print("\nVerified the Full download. No game was launched.",flush=True)
if __name__=="__main__":
    main()
