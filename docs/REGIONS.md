# Add a destination to F8

During a round, **F8** lets the player travel while keeping their size and score. Add an exterior landing to **More regions** by editing `travel/regions.json` in a [source checkout](https://github.com/munument1/Fallout-4-Scrap-Roll) and rebuilding Scrap Roll. The game reads the compiled menu and route script. It never scans the JSON file at runtime.

## Choose a landing

1. In your plugin, place a persistent, enabled **XMarkerHeading** on a broad, level patch of solid ground. Keep clear of doors, encounters, triggers, deep water and low ceilings. Turn the marker toward open terrain.
2. In FO4Edit, find the placed reference (`REFR`) and its exterior worldspace (`WRLD`). Both records must originate in the plugin named in your entry. The marker's base object is Fallout4.esm `00000034`. Use the placed reference's own ID for `marker`. A base object, cell or map marker will fail the landing checks.
3. Record the **local** IDs in hexadecimal. For a regular plugin, drop the first two load-order digits, so `3A000805` becomes `000805`. For a light plugin, drop `FE` and its three-digit light index, so `FE02C805` becomes `805`. Apply the same rule to `world`. Use the final IDs after any compaction.

This format uses a single filename for both lookups. A new marker in another plugin's existing worldspace needs a different routing implementation. The supplied Red Rocket example works because the game master owns both records.

## Edit the list

The default `[]` hides **More regions**. Try the first entry in `travel/regions.example.json` for a base-game check. The second entry illustrates a fictional island. Replace its filename and both IDs with yours. Merge entries into one UTF-8 array in `travel/regions.json`, preserving any destinations you want to keep.

```json
[
  {
    "label": "Red Rocket",
    "plugin": "Fallout4.esm",
    "marker": "1647E8",
    "world": "00003C"
  },
  {
    "label": "Example Island",
    "plugin": "ExampleIsland.esp",
    "marker": "000805",
    "world": "000800",
    "offset": [0, 0, 8],
    "heading": 45
  }
]
```

The list accepts **up to 72 entries** in display order, six per page. **Next** advances one page. **Back** on the first page returns to the main F8 menu. **Keep rolling** closes the menu without moving.

| Field | Rules |
| --- | --- |
| `label` | Unique display name of 1–27 ASCII characters. Start with a letter or digit. The rest may also include spaces, periods, commas, apostrophes, `&`, parentheses, underscores and hyphens. Omit trailing spaces. |
| `plugin` | Exact filename ending in `.esm`, `.esp` or `.esl`. The stem has 1–106 ASCII characters and starts with a letter or digit. Remaining characters may also include spaces, underscores, `+`, periods, apostrophes, parentheses and hyphens. Paths, `..` and `ScrapRollYard.esp` are excluded. |
| `marker`, `world` | Distinct nonzero strings of 1–6 hexadecimal digits without `0x`. Each plugin and marker pair must be unique. Light IDs must fit in `FFF`. The validator enforces this limit for `.esl` files. Check the light flag yourself for other extensions. |
| `offset` | Optional array of three numbers in world X, Y, Z game units. Each may range from −384 through 384. Default `[0, 0, 0]`. The example raises the landing by 8 units. |
| `heading` | Optional yaw in degrees from 0 up to but excluding 360. Omit it or use `-1` to follow the marker. The builder writes offsets and yaw to four decimal places and rejects angles that would round to 360. |

Use each key once. Labels ignore case for duplicate checks. Reserved labels are **Keep rolling**, **Commonwealth**, **Far Harbor**, **Nuka-World**, **Scrap Yard**, **Resume map**, **More regions**, **Back** and **Next**.

## Build and check

Clone or extract the project outside the game and MO2 directories. Follow [the build instructions](BUILD.md) for Python 3.14, NumPy, Pillow, all six DLC, F4SE scripts and Caprica. From the project root in PowerShell, adjust the three paths below to your installation. The first test uses only Python and the project files.

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python -I -B -S test/test_regions.py

$env:FALLOUT4_DATA = "C:\Program Files (x86)\Steam\steamapps\common\Fallout 4\Data"
$env:F4SE_SCRIPTS = "D:\Tools\F4SE\Data\Scripts"
$env:CAPRICA = "D:\Tools\Caprica\Caprica.exe"
& $python -X utf8 -B build_all.py
```

Stop on any error. The build generates matching buttons in `ScrapRoll.esp` and destinations in `Scripts/ScrapRollRoutes.pex`. Install the rebuilt `dist/ScrapRoll-0.1.0-Full.zip` as a single MO2 mod. Enable only one build at a time. Combining several add-ons requires merging the JSON entries and rebuilding, since a later package can overwrite the shared menu and script.

The full build also compiles the example, a seven-entry list and a full twelve-page list. It runs the emitted Papyrus with simulated engine calls to check menu routing and failure handling. To repeat just those checks after a successful build, run `& $python -I -B -S test/test_regions.py --compile-fixtures` in the same shell. Only a live test can establish that your plugin supplies the right records, safe ground and enough space for the camera.

## Try it in a separate MO2 profile

1. Create a disposable test profile with its own INIs and saves. Follow [Profiles and saves](../travel/SAFETY.md). Disable autosaves, keep the default camera and enable just the rebuilt game, its requirements, your destination plugin and its dependencies. Keep campaign saves out of this profile.
2. Launch F4SE through MO2 and choose **New Game**. Follow the [player guide](../README.md) to start a round. Try **F8 → More regions → Back → Keep rolling**. Confirm that the field and progress stay in place.
3. Select your entry. Check the landing position, facing, ground, camera clearance, displayed location, size and score. Roll in several directions. Use F8 to leave and return. Test the first and last entries of each page.
4. Below 24 m, **Scrap Yard** returns to the yard. From 24 m, **Resume map** chooses Boston Streets, from 650 m Greater Boston, and from 16 km Earth. It uses a map entry point. F8 exterior travel remains available independently of F2 door size limits.
5. Quit Fallout 4 completely. With the optional plugin and any mods that depend on it disabled, start another **New Game** using the same rebuilt menu. Its button stays visible. Selecting it should show **Unavailable. F8 to choose again.** Try a working destination next. Quit before switching profiles.

Scrap Roll checks the marker, its base and its world before moving. It then waits for an attached exterior cell, loaded player 3D and a position within 300 horizontal units and 240 vertical units of the intended point. A timeout can occur after movement has started. If a landing goes wrong, quit without saving and fix the entry or marker before starting a fresh test.

Scrap Roll's original source is licensed under [GPL-3.0-only](../LICENSE.txt). Keep the destination plugin separate and document its requirements and license.
