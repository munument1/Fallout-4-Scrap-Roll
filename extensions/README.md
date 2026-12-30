# Scrap Roll catalog builder

Create one installable MO2 ZIP from your local Fallout 4 files. Use Python 3.10 or later. The builder uses only the Python standard library. It reads your selected plugins and mesh filenames without launching Fallout 4 or changing your game files or MO2 profile.

## Build one MO2 archive

Extract the builder outside the game and mod folders. Open PowerShell in the folder containing `BuildCatalog.py`. Adjust the path to your installation.

```powershell
$gameData = 'C:\Program Files (x86)\Steam\steamapps\common\Fallout 4\Data'
python -B BuildCatalog.py --data $gameData
```

The default build selects `Fallout4.esm` and each installed original DLC in official order. It skips Creation Club files, other mods and the high-resolution texture pack unless you explicitly select them. The output is `build/catalog-cli/ScrapRollCatalog.zip` next to the builder. Use `--out` for another ZIP path or folder. A successful build replaces the previous ZIP at that path. Input folders cannot be output locations.

## Include an extra mod

Keep the original game Data folder first. Repeat `--data` for mod folders from lowest to highest priority. Each folder should directly contain a plugin, its BA2 archives or a `Meshes` folder. Add the plugin filenames with `--plugin` in load order, including any required non-default masters. The builder understands ordinary and light plugins, including light-flagged ESP files.

```powershell
python -B BuildCatalog.py `
  --data $gameData `
  --data 'D:\MO2\mods\My object pack' `
  --plugin MyObjectPack.esp `
  --out 'D:\Downloads\Scrap Roll with extra props.zip'
```

Use the same sources and priority as the dedicated play profile. The builder cannot infer an MO2 profile or see its virtual filesystem from a separate process. Keep each selected mod and its assets active. Some mods supply only overrides, scripted objects or unsupported models. Selecting a plugin does not guarantee that it adds usable models.

For a base-game-only build, add `--no-auto-dlc`. This switch keeps `Fallout4.esm` and any explicitly named plugins. For example, this selects the base game and Far Harbor.

```powershell
python -B BuildCatalog.py --data $gameData --no-auto-dlc --plugin DLCCoast.esm
```

The Atlas supports up to 65,536 rows before visual screening. If a large collection exceeds this limit, narrow the selected plugins or add optional limits such as `--max-junk 1000 --max-items 5000 --max-scenery 50000 --max-display 5000`. Zero omits a visual category. Limits keep the first rows in plugin and local form ID order. The actor search lists remain complete and do not consume Atlas rows.

## Install and update

1. Install the single generated ZIP with MO2 in your dedicated Scrap Roll profile. The main Scrap Roll mod is still required.
2. Enable the source plugins first. Load `ScrapRollExtras.esp` before `ScrapRollAtlas.esp`. Both plugins sit at the ZIP root.
3. If an existing catalog supplies those filenames, disable that catalog or let the new ZIP win both conflicts. Keep both plugins from the same build.
4. Rebuild after changing selected sources, overrides or plugin order. Keep personal campaign saves separate.

The final ZIP contains exactly these two plugins. The originals supply all model files at runtime. The printed totals distinguish database rows, usable visual mappings and distinct course models. Several records can share a model. Screening can leave rows without a visual.

## Portable builder files

Preserve this folder layout when distributing the builder. No game data, SDK, generated sidecar or project QA files are needed.

```text
BuildCatalog.py
extensions/
    __init__.py
    actor_zones.py
    catalog.py
    core_ids.json
    make_extras.py
    README.md
    screen.py
tools/
    atlas.py
    contact.py
```

## Developer-only list generation

The low-level generator produces a list-only ZIP and a developer JSON sidecar. Use `BuildCatalog.py` above for normal installation. To inspect a base game and six-DLC sidecar, explicitly name those seven sources in load order.

```powershell
python -B extensions/make_extras.py `
  --data $gameData `
  --plugin Fallout4.esm `
  --plugin DLCRobot.esm `
  --plugin DLCworkshop01.esm `
  --plugin DLCCoast.esm `
  --plugin DLCworkshop02.esm `
  --plugin DLCworkshop03.esm `
  --plugin DLCNukaWorld.esm `
  --out extensions/display
```

The low-level command defaults to `extensions/out`. Its `--out` takes a directory. It reads `qa/catalog.json` when present and falls back to `extensions/core_ids.json`. The portable builder always uses `extensions/core_ids.json` to skip the 200 base-game IDs in the core. Rebuild the portable list when that whitelist changes.

`ScrapRollExtras.json` is a developer sidecar. It records the exact load-order inputs, used masters, ordered model metadata, search identities, counts, exclusions and hashes. It stays outside the game and the install ZIP. The Extras ESP contains only a TES4 header and a group of new form lists. Nine root lists describe the catalog and its locations. Smaller lists cover individual cells and outdoor neighborhoods. The plugin has no asset payload, placed references, actor changes, world overrides, scripts or user settings.

To rebuild the matching developer pair and record its catalog hash in `extensions/display/atlas-summary.json`, run the following command after generating the sidecar.

```powershell
python -B tools/atlas.py --source extensions/display --output build/Expanded
```

## Runtime contract

Resolve each list with `Game.GetFormFromFile(localID, "ScrapRollExtras.esp") as FormList`. Treat a missing plugin or an empty list as no extension for that category.

| Local ID | JSON key | Use |
| --- | --- | --- |
| 0x800 | junk | Additional named MISC objects with valid component data |
| 0x801 | blocked | Persistent placed inventory references to reject by identity |
| 0x802 | items | Screened armor, weapons, ammunition, consumables, readable objects and ingredients |
| 0x803 | scenery | Appearance only for STAT, MSTT, TREE, SCOL, FURN, CONT, ACTI, FLOR and DOOR |
| 0x804 | display | Appearance only for additional junk and inventory models on a generated course |
| 0x805 | actors | NPC_ bases for nearby actor searches, excluding the player |
| 0x806 | leveled | LVLN bases for searches by original leveled actor list |
| 0x807 | worlds | WRLD identities in the outdoor actor index |
| 0x808 | cells | CELL identities in the indoor actor index |

The four model arrays contain `plugin`, `form_id`, `group`, `edid`, `obnd`, `modl` and `has_full` in the exact order of each list's LNAM entries. Form IDs are integers local to the owning plugin. A light master uses its 12-bit local number. File references use ordinary on-disk master slots. The game remaps these to runtime IDs. Never insert a runtime FE index into the generated ESP. Bounds use minimum XYZ followed by maximum XYZ. Model paths are relative to `Meshes`. Armor uses its ground model from MOD2 or MOD4.

The two search arrays contain only `plugin` and `form_id`, sorted by owning master slot and local ID. They include every winning NPC_ or LVLN base owned by a selected plugin, except deleted records and the player base `Fallout4.esm|000007`. They cover unnamed, scripted, unique and dynamically spawned actors. A placed ACHR reference has its own ID and stays out of these lists. The base game and six original DLC in the tested installation supplied 4,362 NPC_ and 375 LVLN entries.

Use these lists only to find candidates. Check each live reference before interaction. An indexed base may belong to a quest or have multiple instances, and unselected plugins may introduce other bases. A plugin that supplies only actor bases can become a required master even when all its visual rows are omitted. Older catalogs without the search lists can be rebuilt with the current builder.

### Actor locations in schema 3

The builder follows each placed actor's original owner through the selected load order. A later placement replaces its old position. A winning deletion removes the placement. For outdoor actors the builder uses the world and the actual XY position, including persistent actors stored under a distant parent cell. Indoor actors use the owning cell. Disabled placements and corpses can appear in the index. Only bases in `actors` or `leveled` can be candidates.

* Indoors, find the zero-based cell index `i` in `ActorCells` and read local list `0x1000 + i`. Its editor ID is `ActiveCell` followed by the index.
* Outdoors, find the zero-based world index `w` in `ActorWorlds`. Divide X and Y by 4096 and round each result down to get `gx` and `gy`. A position of −0.1 belongs to grid coordinate −1. Read local list `(w + 1) * 65536 + (gx + 128) * 256 + gy + 128`. A name such as `ActiveWorld0XM3Y4` identifies world 0 and grid coordinates −3, 4.
* Each outdoor list already includes the eight neighboring buckets. A center with no placements of its own can therefore have a list. Out-of-range coordinates, missing locations and empty neighborhoods have no list. Use the broader search when an entry is missing or the actor has moved, spawned dynamically or come from an unselected mod.

The local ID layout accommodates up to 254 worlds and 61,440 interiors. Both grid coordinates must lie between −128 and 127 inclusive. The builder omits out-of-range buckets and rejects builds exceeding the world or interior count limit.

The sidecar stores `worlds` and `cells` as owner and local ID pairs in master order, then local ID order. Each entry in `zones.interiors` parallels a cell. Each entry in `zones.exteriors` is `[w, gx, gy, members]`, sorted by the first three values. Membership numbers index the concatenated `actors + leveled` array from zero. Each list contains unique bases sorted by their resolved master and local ID. These lists do not change the four visual arrays or their Atlas indices.

In the tested base game and six DLC, all 10,391 surviving placed actors were covered, including 1,155 persistent references. The build produced 4,035 outdoor lists across 10 worlds and 386 indoor lists. The median outdoor list had five bases and the largest had 72. The median indoor list had three and the largest had 56. These are counts from authored positions. AI schedules and quest state can change where actors appear during play.

### Display models

Schema 3 retains `display` and `display_sources` from schema 2. A modular gun may have a dummy receiver instead of a complete ground model. For a reviewed match, the row keeps the original WEAP identity for localization and uses the installed STAT model path and bounds. The optional donor is recorded under `display_sources[str(index)]`, using the zero-based index in `display`. Read the supplied row's model metadata when constructing the inert companion. A matching static can already exist as an unnamed scenery entry. Never spawn the original weapon.

Resolve names through the loaded game. A false `has_full` is allowed only for scenery, so a controller can supply a generic English category when necessary. Keep filenames and editor IDs out of the HUD.

**Use 0x803 and 0x804 only as appearance selectors for separately authored inert objects.** Never disable, move, activate or remove the original references. These lists can represent occupied furniture, doors, precombined references, live containers, workshop pieces or inventory objects used in scripts. Keep both lists out of world pickup scans. Never spawn the source base objects as proxies.

## What screening covers

For the four visual lists, the tool rejects deleted and disabled bases, scripted bases, absent or invalid bounds, missing model paths and known helper assets. It checks filenames in loose Meshes folders and matching GNRL archives. Rendering quality needs a separate visual check. Unnamed scenery is retained. A missing model, unusual archive layout or dummy weapon receiver can remove an otherwise familiar item.

Inventory pickups additionally exclude the core list, non-playable records, keys, suspected story objects, special equipment, recognizable quest targets and dangerous placed-reference metadata. Temporary scripted or linked placements remove the whole base from the pickup lists. Persistent risky placements for otherwise eligible items go to 0x801. The generator never converts temporary references into persistent references. The JSON `excluded` object summarizes the rejection reasons for the original pickup and scenery lists.

The separate `display` list recovers some ordinary models excluded from world pickup due to scripted, owned or linked placements. It also recognizes a small set of official weapons, common supplies and ammunition mentioned by game scripts. Reviewed exceptions require the expected owner, group, local ID, editor ID and original source plugin as the winning record. A detected explicit quest alias, quest-targeted placement, non-playable base or scripted base excludes the model. Additional books and notes stay outside this list. `display_by_type` counts the recovered entries. They remain in the original exclusion totals.

The atlas skips entries marked as placeholders in either the editor ID or model path. This catches two stock appliance models that share a pink development texture. The skipped rows keep their positions so other records and labels still line up. Regenerate the pair after installing a replacement that changes a model path.

Static screening cannot identify every dynamic quest alias, script-spawned object, ownership change or save-specific interaction. Check the actual loaded reference before use. Reject 0x801 members, disabled or deleted objects, persistent and owned objects, quest items, linked or scripted placements, and anything in an inaccessible cell. If those checks are unavailable, use the model through an inert proxy. A form list alone does not authorize editing its original references.

## Developer access and validation

```python
from extensions.catalog import iter_records

for rec in iter_records([game_data], ["Fallout4.esm"], groups={"STAT", "TREE"}):
    print(rec.plugin, rec.form_id, rec.group, rec.edid, rec.file, rec.obnd, rec.modl)
```

The iterator exposes unscreened winning records for research. Its `plugin` identifies the original owner and `file` identifies the plugin providing the winning data. It can include scripts or empty models. Use the JSON lists for a screened atlas.

```powershell
python -B test/test_catalog_cli.py
python -B test/test_catalog_cli.py --data $gameData
python -B extensions/test_extensions.py
python -B extensions/test_extensions.py --audit extensions/display --data $gameData
```

These tests are included in the development project. The CLI tests run an isolated copy of the portable kit under `build/catalog-cli`. The optional `--data` test expects the base game and all six DLC. It writes a paired ZIP to that directory and checks every active model path, bounding box, list index, tier assignment and actor search identity. For a low-level sidecar audit, repeat all the original `--data` roots. The local audit reads the selected masters again and checks format, list order, model metadata, actor identities, hashes and filters. Gameplay still needs separate testing.
