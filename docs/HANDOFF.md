# Scrap Roll development handoff

This branch saves work in progress on 31 December 2026. Start here before using the player guide. Some of its locations and test cases still describe the previous build.

## Open the checkout on another Windows PC

```powershell
git clone --branch wip/2026-12-31-mouse-hud-castle https://github.com/munument1/Fallout-4-Scrap-Roll.git
Set-Location Fallout-4-Scrap-Roll
git log -2 --oneline
```

For an existing clone, fetch origin and switch to the branch above. The repository includes the Papyrus scripts, board and asset generators, source artwork, four original tracks, HUD generator, tests and GPL license. The Fallout 4 data, compiled game files, local test rig, game captures, saves, personal settings and credentials stay off GitHub.

Follow [BUILD.md](BUILD.md) for Python 3.14, NumPy, Pillow, Caprica, F4SE and the Steam game data with all six expansions. Use a dedicated MO2 profile with its own saves and INIs. The playable archive is built locally with one regular ESP and two BA2 archives. The high-resolution DLC is unnecessary.

## Two recovery points

- **Current branch tip** contains the requested four starts and unfinished removal of the practice yard. The full build and a live run of these route changes are pending. Expect the board packing or checks to fail until the edits below agree.
- **[4e70b40](https://github.com/munument1/Fallout-4-Scrap-Roll/commit/4e70b408f670d43af4ed43c5dd4a8e4ef0c5b51c)** records the previous mouse and HUD test, including the old yard. The Run, Drive and Motion scripts were recompiled and matched the three tested PEX files byte for byte. To keep a separate working copy of that point, run the following in this checkout.

```powershell
git worktree add --detach ..\ScrapRoll-movement-test 4e70b408f670d43af4ed43c5dd4a8e4ef0c5b51c
```

The original main branch was left at `e084d6e` during handoff. It has the faster soundtrack and the earlier keyboard controls.

## Resume the four-start change

1. Keep **Here, Diamond City, Goodneighbor, The Castle** and Back in the setup menu. The Castle is the Minutemen fort. Route 13 uses the stock courtyard marker `0003E505` with an offset of (−64, 1088, 44). The terrain and navigation data were checked offline. Check the actual landing, event suppression and player control in game.
2. Keep F8 travel to the Commonwealth, Far Harbor and Nuka-World. Slot four selects The Castle below 24 m and resumes the current collection board at larger diameters. Long F7 returns to the board landing or uses the Starlight outdoor escape with its existing fallbacks. Keep the practice yard out of every path.
3. Finish the change in `travel/yard/scale_cells.py`. The revised `build_yard.create()` produces only the shared weather region. The old assembler and verifier still expect a complete yard module. Retain the seven collection boards and their original IDs, landing markers and dependencies. The internal build filename `ScrapRollYard.esp` also covers these boards.
4. Align `tools/release.py`, `test/test_lod_tables.py`, `test/yard_lots.py` and `test/mechanics.py` with the seven boards, the four choices and removal of YardReplay and FaceYard. Check remaining test and documentation references to the practice area. Rebuild with `build_all.py` before running the route and motion checks. The new route script compiled separately, but the complete package has yet to be verified.
5. Keep the English controls and instructions. Item names should come from the user's installed language. The pilot stays at 17% of normal size while the ball grows. The maximum starting size is 2.90 m.

## Reproduce the movement issue

The reference game used Fallout 4 1.11.240.0 and F4SE 0.7.9. The last in-game check used the single-plugin build at the earlier checkpoint. The Vault 111 ball showed its E / Enter prompt. One 0.18 m round reached the former yard about 14 seconds after selection. Three objects attached and the F6 result returned to the main menu.

The screen rendered about 59 frames per second during a forward run. The mover advanced only 24 times in 4.12 seconds. Walking is engine-controlled, but the ball still lags and can swing toward the camera when backing up. Start with `papyrus/ScrapRollDrive.psc` and `ScrapRollMotion.psc`. Inspect the pivot and child links in `ScrapRollRun.BuildOrb` before trying a direct engine attachment. Preserve rolling, long-object lift, contact sampling, camera tracking, jump and cleanup. Verify mouse turns and sidesteps in the Commonwealth with objects attached. Foot animation and hand contact still need visual review.

The control card appeared on the right. The score at the upper left was missing in a capture even though the script reported successful HUD writes. Verify both together and the separate hat prompt near the Vault 111 lift. The generator lives in `tools/controls_art.py`.

The [frame callback experiment](../experiments/frame-follow/Motion.cpp) contains only a registration scaffold and a pass-through sample. Windows application control blocked the test DLL with error 4551 before it could initialize. The experiment is excluded from the build. No DLL is shipped and no security settings were changed.

After gameplay is stable, capture real Commonwealth play with a visibly loaded, rolling ball and the faster original soundtrack. Keep any Nexus draft unpublished and any video unlisted. No new media was posted as part of this source handoff.
