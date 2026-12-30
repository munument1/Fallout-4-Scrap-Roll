# Build Scrap Roll from source

To play an existing download, follow the [player guide](../README.md). To build the game, extract **ScrapRoll-0.1.0-Source.zip** to a short, writable Windows path or use a complete source checkout. Keep it outside Fallout 4, the game’s Data folder and your mod manager. Open PowerShell in the folder containing `build_all.py`.

## Inputs

- The Steam PC game with all six original expansions, the master files, BA2 archives and English string tables. The reference installation used Fallout 4 1.11.240.0.
- The matching Fallout 4 Script Extender (F4SE) scripts. Use the unpacked `Data\Scripts` directory containing `ScriptObject.pex`. The reference installation used F4SE 0.7.9.
- A Fallout 4 compatible `Caprica.exe` with its dependencies, outside the project. Pass the full executable path.
- Python 3.14 for Windows, NumPy and Pillow with DXT1 and BC5 DDS writing support. The reference environment used Python 3.14.5 and the package versions below.

The source includes the [original texture artwork](../art/PROVENANCE.md), [harbor generation records](../art/harbor/prompts.json) and shared road and bark inputs under `art/shared`. It also includes four original music tracks in `audio`. The game uses 48 kHz stereo WAV files for *Rollout*, *Cap Parade*, *Harbor Hop* and *Orbit Soda*. The MP3 copies are for listening outside the game. The source archive is self-contained apart from the game, F4SE and build tools.

## Build the Full ZIP

Set the three input paths for your installation. The environment variables below also make the same inputs available to the individual tests. Keep Python assertions enabled and leave `FO4_PEX_TOOLS` unset so the compiler uses the included readers.

```powershell
py -3.14 -m venv .venv
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install numpy==2.4.6 Pillow==12.2.0

$env:FALLOUT4_DATA = "C:\Program Files (x86)\Steam\steamapps\common\Fallout 4\Data"
$env:F4SE_SCRIPTS = "D:\Tools\F4SE\Data\Scripts"
$env:CAPRICA = "D:\Tools\Caprica\Caprica.exe"
& $python -X utf8 -B build_all.py
```

The wrapper also accepts `--data`, `--f4se-scripts` and `--caprica`. It can find Caprica on `PATH`. It reads the installed files without launching the game or changing a profile. Stop on any error. A successful build ends with `Verified the Full download. No game was launched.`

| Output | What to use it for |
| --- | --- |
| `dist/ScrapRoll-0.1.0-Full.zip` | Install this single Data-level archive in Mod Organizer 2 (MO2). It contains one regular `ScrapRoll.esp` and two BA2 archives. |
| `qa/boards.json` | Inspect the map sizes, model bounds, lot origins, pickup titles and installed model references. |
| `qa/mechanics.json` and `qa/motion.json` | Review the compiled script checks with simulated engine calls. |
| `build/survey` | Local Commonwealth placement cache. Keep it out of downloads. |
| `build/Arcade` and `build/Expanded` | Staged runtime and catalog inputs for the package checks. |

The build keeps seven intermediate record sets in the project for inspection. Only install the ZIP in `dist`. The linker in `tools/merge_plugin.py` combines the records using the base game and six expansions as masters. The main records keep their local IDs. The perk, helmet and entry list move to 0x1000, 0x1100 and 0x1200. The map block adds 0x79E000, the source lists add 0x7C0000 and low visual index records add 0x1000. Encoded effect, art and geometry IDs stay intact. The linker checks references and group labels and rejects collisions. A regular slot is required for this record count.

`tools/pack_ba2.py` writes Fallout 4 v1 archives. `ScrapRoll - Main.ba2` carries general assets, including stored WAVs. `ScrapRoll - Textures.ba2` carries DDS mip chains. The release check reopens the ZIP and decodes both archives to compare all member bytes with the staging tree. No external archive utility is required.

Keep `dist` dedicated to the Full ZIP. The release checker rejects extra files there. For a clean rebuild, start in a fresh extraction. If the input checks fail, verify the master versions, archives, language, F4SE scripts and paths before trying again.

## How the maps are built

`tools/boards.py` builds seven playfields, each with its own support surface in the internal map module. The [map scale guide](SCALE.md) explains completion and the [travel guide](LOCATIONS.md) describes the landings.

| Menu name | Stage key | First diameter | What the board supplies |
| --- | --- | ---: | --- |
| Boston Streets | `City` | 24 m | Collectible buildings and landmarks above fixed streets and terrain |
| Greater Boston | `Relief` | 650 m | Lots that combine land, roads and buildings above a fixed water surface |
| Earth | `Earth` | 16 km | World map with the Boston target on the northeast US coast |
| Far Harbor | `HarborCity` | 24 m | Coastal houses, piers, lighthouse and observatory |
| The Island | `HarborRelief` | 650 m | Regions along the island coastline and inland lakes |
| Nuka-Town USA | `NukaCity` | 24 m | Park buildings, rides, monorail and coaster |
| Nuka-World | `NukaRelief` | 650 m | Park zones and the surrounding terrain |

For the two Boston boards, `tools/commonwealth_survey.py` reads placements in the Commonwealth worldspace of `Fallout4.esm`. `tools/commonwealth_terrain.py` reads heights and water levels. The board generators use installed model and texture paths alongside original geometry and artwork. The game resolves these paths from the player’s own archives. A collectible lot may use a different model up close. Both detail levels belong to one pickup.

The DLC procedures in `tools/dlc_terrain.py`, `tools/dlc_ground.py` and `tools/dlc_landmarks.py` use the local expansion masters. `tools/world_zones.py` reads region boundaries and partitions the wider areas by native exterior sub-block. `tools/lot_titles.py` writes the per-installation spatial index during the build. The public source bundle omits that generated file. `tools/pile.py` produces the raised ball covers from the [registered shell sheets](../art/shell/prompts.json), `tools/shell_objects.py` and `tools/shell_streets.py`.

Earth uses the bundled Natural Earth outlines in `art/earth-land.json`. The final Boston pickup uses `art/boston-land.json`, a separate MassGIS boundary that sets the **28.12 km** collection threshold. Both inputs work offline.

The wrapper also builds the materials, ball and prop meshes, hat, poses, transition movies, travel routes and catalog. To change generated scripts, edit their inputs and run the full build again.

| Generated file | Edit these sources |
| --- | --- |
| `papyrus/ScrapRollData.psc` | `tools/objects.py` and the course catalog |
| `papyrus/ScrapRollLots.psc` | `tools/lot_titles.py` and the board generators. The title and spatial tables use `qa/boards.json`. |
| `travel/ScrapRollRoutes.psc` | `travel/build_routes.py`, `travel/ScrapRollRoutes.psc.in` and [F8 region data](REGIONS.md) |

## Check an existing build

Run these commands from the same source directory with the environment set above. The first repeats the offline checks and compares the existing Full ZIP to the staged files. It can refresh local reports. The second only checks the archive against its build inputs.

```powershell
& $python -X utf8 -B build_all.py --verify-only
& $python -I -B -S tools/release.py --check
```

For a focused map check after the build, run the following scripts. The optional `--local` check compares the existing survey cache with the installed master. The other tests cover catalog lookup, levels of detail, generated lot data, contact along a swept path, scoring and restoration.

```powershell
& $python -X utf8 -B test/test_harbor_survey.py --local
& $python -X utf8 -B test/test_harbor_catalog.py
& $python -X utf8 -B test/test_ground_scale.py
& $python -X utf8 -B test/test_ground_edges.py
& $python -X utf8 -B test/ground_anchors.py --max-gap .01 --max-sink .01 --max-size-diff .01
& $python -X utf8 -B test/test_drive_pex.py
& $python -X utf8 -B test/test_lod_tables.py
& $python -X utf8 -B tools/lot_titles.py --check
& $python -X utf8 -B test/test_lot_grid.py --boards qa/boards.json --pex build/Arcade/Scripts/ScrapRollLots.pex
& $python -X utf8 -B test/test_world_zones.py --local
& $python -X utf8 -B test/test_dlc_terrain.py --local
& $python -X utf8 -B test/test_dlc_landmarks.py --installed
& $python -X utf8 -B test/test_facade_shading.py --require-receive
& $python -X utf8 -B test/yard_lots.py
```

The street check reads the active placements from the internal map module and measures the rendered mesh triangles. It compares six vehicles and their nearest surveyed road panels on both maps. Each wheel is checked against the highest local road or ground surface below it. Water and unrelated elevated decks do not count as support. The steering checks run compiled Papyrus against simulated engine calls.

The full build also compiles example region lists. To repeat that step, run `& $python -X utf8 -B test/test_regions.py --compile-fixtures`. The [playtest checklist](PLAYTEST.md) separates the simulated checks from the in-game tests for camera, timing, travel and collisions. Use a [dedicated MO2 profile](../travel/SAFETY.md) and a new character for every session.

For the archive and catalog test suites, run the following commands. Add `--data $env:FALLOUT4_DATA` to the catalog CLI test to include the installed game and all six expansions.

```powershell
& $python -I -B -S test/test_pack_ba2.py
& $python -I -B -S test/test_merge_plugin.py
& $python -I -B -S test/test_release.py
& $python -I -B -S test/test_source_bundle.py
& $python -I -B -S test/test_catalog_cli.py
& $python -I -B -S extensions/test_extensions.py
```

## Street pickups

`tools/street_ids.json` contains a base form, a category and a sorted list of placed references per row. Category 1 covers movable Commonwealth objects. Category 2 covers vehicles and adds the destruction-stage check. The build writes only base forms to the discovery list. `tools/street_props.py` emits the exact reference and base checks into `ScrapRollData`. Rebuild the ESP and Papyrus scripts together when editing the list.

A matching mesh or base form alone is insufficient. Review each placed reference for precombined geometry, linked records, scripts, overrides, ownership, damage, quest use and collision. Check the Atlas mapping and test the placement on a disposable character. `test/verify_atlas.py` checks the compiled lookup and negative cases without running Fallout 4.

New F8 destinations can use the existing outdoor starter items. Follow [the region guide](REGIONS.md) for the travel entry. Registration does not add the location's buildings or edit its precombines.

## Repack the sources

The following commands write and verify `build/verification/ScrapRoll-0.1.0-Source.zip` and its `.zip.sha256` sidecar. The packer uses an explicit file list in `tools/source_bundle.py`. It excludes the installed game, local caches, generated packages and private test captures. To check a downloaded ZIP before unpacking, compare `Get-FileHash -Algorithm SHA256` on the file with the supplied digest.

```powershell
& $python -I -B -S tools/source_bundle.py
& $python -I -B -S tools/source_bundle.py --check
```

To create developer fixtures, the standalone catalog builder and a checksum list under `build/verification`, run `& $python -I -B -S tools/release.py --internal`. This is separate from the Full download.

## Verify the boundary data

The first command checks the bundled Boston outline. For a separate comparison, download the [MassGIS survey archive](https://s3.us-east-1.amazonaws.com/download.massgis.digital.mass.gov/shapefiles/state/townssurvey_shp.zip) and give the second command the path to that ZIP. See [Map scale](SCALE.md) for the reference digest and measurement.

```powershell
& $python -X utf8 -B tools/boston_scale.py --check
& $python -X utf8 -B tools/boston_scale.py --check --from-zip .\townssurvey_shp.zip
```
