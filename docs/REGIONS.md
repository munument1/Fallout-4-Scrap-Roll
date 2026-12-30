# Add a destination to F8

During a round, **F8** lets the player travel while keeping their size and score. Add an exterior landing to **More regions** by editing `travel/regions.json` in the source tree and rebuilding Scrap Roll. The game reads the compiled menu and route script. It never scans the JSON file at runtime.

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

This development snapshot includes the offline menu builder. Run `python -I -B -S test/test_regions.py` before proposing changes. The complete game build and live landing checks will follow. Never test an unverified landing on a campaign save.
