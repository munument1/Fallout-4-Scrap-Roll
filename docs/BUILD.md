# Build and verify the checkpoint

Use Windows PowerShell in the repository root. Keep Python assertions enabled. The commands read your local files, write to `build/collect` and never start a game, alter a save or touch MO2. The previous project's `build_all.py` and region scripts are outside this build.

## 1. Open a copy

Use the [fresh clone instructions](../README.md#resume-on-another-pc) or keep your current worktree intact and add a sibling from an existing clone.

```powershell
git fetch origin refs/heads/wip/collector:refs/remotes/origin/wip/collector
git worktree add -b collector-local ..\ScrapRoll-Collector origin/wip/collector
Set-Location ..\ScrapRoll-Collector
py -3.14 -m venv .venv
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install -r requirements.txt
```

The first command fetches this branch even if the original checkout only tracked main. Choose a fresh worktree path and local branch name. In a later PowerShell window set `$python = ".\.venv\Scripts\python.exe"` again.

## 2. Verify assets without the game

```powershell
& $python -B -X utf8 collector/check.py --reference
& $python -B -X utf8 test/collect/lightbox.py
Start-Process ".\build\collect\lightbox.html"
```

Expected output includes `Matched the recorded checkpoint.` The check decodes the SWF timeline, round-trips nine NIF buffers, validates the twenty display slots, and checks the headers of three unconnected collision experiments. There are no game data reads in this mode. The lightbox works offline and displays only the original artwork unless captures are explicitly supplied.

## 3. Rebuild the attachment test

Reference environment

| Input | Tested value |
|---|---|
| Python | 64-bit CPython 3.14.5, NumPy 2.4.6 and Pillow 12.2.0 |
| Steam Fallout 4 | 1.11.240.0, seven master files with the base game and six original DLCs |
| Game archives | `Fallout4 - Meshes.ba2` and `Fallout4 - Misc.ba2` |
| F4SE | 0.7.9 unpacked scripts including `ScriptObject.pex` and `UI.pex` |
| Compiler | Fallout 4 compatible Caprica with its DLLs, available locally |

Set these paths for the current process. The scripts directory holds the PEX files themselves. The game files, F4SE and compiler are external prerequisites. The high-resolution DLC, Creation Kit, MCM, OpenCV and any private game test harness are unnecessary for this build.

```powershell
$env:FALLOUT4_DATA = "C:\Program Files (x86)\Steam\steamapps\common\Fallout 4\Data"
$env:F4SE_SCRIPTS = "D:\Tools\F4SE\Data\Scripts"
$env:CAPRICA = "D:\Tools\Caprica\Caprica.exe"
& $python -B -X utf8 collector/check.py --probe --reference
if ($LASTEXITCODE) { throw "Check the input paths and the report before testing" }
Get-FileHash .\build\collect\Probe\* -Algorithm SHA256
```

The test compiles `SRCProbe.psc`, builds the hat against the installed skeleton, scans master records, checks allow and deny examples and unpacks both archives for byte comparison. The generated catalog and future shell are checked separately. The diagnostic deliberately contains only the eight records of the in-game experiment.

| Local output | Purpose |
|---|---|
| `build/collect/Probe/ScrapRollCollector.esp` | ESL-flagged test ESP with a quest, four equipment records and three activators |
| `build/collect/Probe/ScrapRollCollector - Main.ba2` | Probe meshes, materials and compiled test script |
| `build/collect/Probe/ScrapRollCollector - Textures.ba2` | Original compressed textures |
| `build/collect/preview/sky.swf` | Independent offering animation. The probe never plays this file. |
| `build/collect/report.json` | Results of the **last** check, including hashes in probe mode |

When editing the source, run without `--reference` to produce the current report, then compare it with [the recorded baseline](../test/collect/reference.json). A different master revision, compiler or compressor can change the bytes. Investigate differences before updating the baseline. A successful build does not demonstrate movement. Continue with [the in-game reproduction](PROBE.md).

## 4. Build the ball-follow test

The ball is moved by a small F4SE plugin, `native/src`. One DLL targets Fallout 4 **1.11.240** (F4SE 0.7.9), **1.10.984** (F4SE 0.7.2) and **1.10.163** (F4SE 0.6.23). **1.10.984 and 1.10.163 are untested.** The DLL has the entry points and the addresses, but has never run in those game versions. Each game version needs its own [Address Library](https://www.nexusmods.com/fallout4/mods/47327) file. Visual Studio C++ build tools for x64 are required. Fetch the two SDKs at the tested commits into a folder outside the repository.

```powershell
git clone https://github.com/Dear-Modding-FO4/commonlibf4.git D:\SDK\commonlibf4
git -C D:\SDK\commonlibf4 checkout 98f464a5f4167f3d4954b1f7773d2b39b4b6c9ef
git -C D:\SDK\commonlibf4 submodule update --init
git clone --branch v1.16.0 --depth 1 https://github.com/gabime/spdlog.git D:\SDK\spdlog
.\native\build.bat D:\SDK\commonlibf4 D:\SDK\spdlog D:\Build\ScrapRollCollector OFF
```

The fourth argument is `ON` for the build with measurements (`SRC_DIAGNOSTICS`, one extra export) and `OFF` for the normal one. Never distribute the `ON` build. The first build compiles the SDK and takes a few minutes. Later builds take seconds. The motion math has its own checks, which run without the game.

```powershell
.\native\build.bat D:\SDK\commonlibf4 D:\SDK\spdlog D:\Build\ScrapRollCollector OFF follow_test
D:\Build\ScrapRollCollector\follow_test.exe
```

Package the DLL with the equipment and the ball. `--marks` puts green spots on the ball so its turning can be seen.

```powershell
& $python -B -X utf8 collector/check.py --follow --dll D:\Build\ScrapRollCollector\ScrapRollCollector.dll
& $python -B -X utf8 collector/check.py --follow --marks --dll D:\Build\ScrapRollCollector\ScrapRollCollector.dll
```

The moving picture of the first quest is drawn by `collector/emblem.py`, which needs `opencv-python==4.13.0.92`.

The results are `build/collect/Follow` and `build/collect/FollowMarked`. Both contain the ESP, two BA2 files and `F4SE/Plugins/ScrapRollCollector.dll`. The script `SRCCollector` in them needs the F4SE scripts (`F4SE_SCRIPTS`) and the Caprica compiler (`CAPRICA`) at build time. Continue with [the follow test](FOLLOW.md). If Windows blocks the DLL with error 4551, Smart App Control is on. Tell the owner of the PC instead of changing security settings.

## Optional frame inspection

To render individual PNGs from the decoded timeline, install the optional rasterizer in this venv. The public preview uses frames 45, 127 and 182. The original timeline has no audio track.

```powershell
& $python -m pip install opencv-python==4.13.0.92
& $python -B -X utf8 test/collect/inspect_sky.py 45 127 182
```

To view your own test captures locally, put PNGs named `gear.png`, `firstfree.png`, `forward.png` and `lastfree.png` in a separate folder. Append `--shots "D:\MyCaptures"` to the lightbox command. Each present image is embedded in that local HTML file. Keep it out of Git.
