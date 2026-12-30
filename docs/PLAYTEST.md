# Testing Scrap Roll

Use the [installation steps](../README.md) and a [dedicated Mod Organizer 2 profile](../travel/SAFETY.md) with its own INI files and saves. Enable the Full package, Fallout 4 with all six expansions and the matching F4SE scripts. Disable other mods and autosaves. Launch F4SE through MO2 and choose **New Game** for each session. Keep campaign saves out of this profile.

The following checks describe expected behavior for the three-map build. The [earlier gameplay samples](#earlier-gameplay-checks) document a previous course. Record the game and F4SE versions, starting size, mode, landing and last action when reporting an issue.

## Quick checks in the game

1. Confirm Nate or Nora at the mirror. Wait for the cryopod to open in Vault 111. Check that the two locked passage doors open, the radroaches are gone and F6 cannot start a round inside.
2. Take the Pip-Boy from the skeleton. Close the status screen with **Tab**, then use the **Vault Door Controls**. Cross the extended bridge. After the gear door opens, look for the party hat to the left of the lift gate. Press **E** nearby to wear it or leave it there.
3. Ride the lift to the surface. Wait by the orange ball. Setup should open only when you press **E** or **Enter** nearby. If the starting ball is missing, stand in open space outside power armor and press **F6** while idle.
4. Choose **Free Play → 0.18 m Tiny → Scrap Yard**. Wait for **Go!**. Drive through the first line of props and check that the diameter and count increase. Choose **Here** instead to try the Commonwealth outside Vault 111.

| Input during a round | What to check |
| --- | --- |
| **W** and **S** | W drives forward. Release W and hold S to brake, then reverse. Allow time for the change of direction. |
| **A** and **D** | Turn left and right. Start a turn before reaching a pickup. Try the same turn with a larger ball. |
| **Space** | Jump on clear ground. Check that the ball rises and settles with the pilot. |
| **F3** | Toggle the four-track instrumental playlist off and on. |
| **F4** | Toggle the green party hat while the pilot is visible. |
| **F2** | Request a supported local route. On a miniature map, expect a reminder to use F8. |
| **Tap F7** | Reset the camera. The view returns to third person, the pilot stays put and the clock keeps running. |
| **Hold F7 for at least one second, then release** | On a map, return to its landing with the same size and score. Elsewhere, use the escape checks below. |
| **F8** | Open region travel. **Keep rolling** closes the menu without moving. |
| **Enter** | End Free Play or Scavenge early. Dismiss the result and press Enter again to choose another round. |
| **F6** | Ask to return to the main menu. **No, keep playing** resumes the round. **Yes, end round** shows the result, then returns to the main menu after dismissal. |

For a long object, choose **More sizes → 1.48 m Long tools → Scrap Yard**. Roll a broom through a complete turn. The handle should lift the center when it reaches the ground. At **6.50 m Timber**, collect several trees and try a short F7 tap. Watch for a clear view of the ball after the camera resets.

## Check the three maps

Start in **Free Play → More sizes → Map sizes**. Try each landing directly. The first landing in each row is also the destination when the ball grows into that map. Cross **24 m**, **650 m** and **16 km** during play to check the automatic transfers. Look for the closing iris, a clear view after loading, the new location and the same score. Wait for control to return before driving.

| Map and starting sizes | Landings | What to check |
| --- | --- | --- |
| **Boston Streets** · 24 m, 55 m, 200 m | South End, Ballpark, Seaport | Pause after arrival. A stationary ball should score nothing. Roll through the center of a building or block, then cross the same spot again. The lot should score once. Streets and ground stay in place. |
| **Greater Boston** · 650 m, 1.20 km, 2.10 km, 6.50 km | South Shore, Charles River, Harbor | Roll across the shore. Sections of land, roads and buildings should come up together. Water remains visible. Return over a cleared area to check for repeat scores. |
| **Earth** · 16 km | Atlantic approach | Collect city centers. At **28.12 km**, follow the directions beside **BOSTON Ready** to the gold ring on the northeast coast of the United States. Roll over the Boston outline to finish. |

On **Boston Streets**, approach the skyline from the harbor. Check the double deck at Mass Bay Medical Center, the ballpark and the highway ramps on the northwestern ridge. Move toward a building, back away and approach it again. A change of detail should leave one building in place until its lot is collected. When a lot comes up, watch for buildings left hanging over the cleared ground.

On either Boston map, clear a recognizable lot. Use **F8 → Far Harbor**, then **F8 → Resume map** and revisit the lot. It should stay cleared until the next round. Start a new round at the same size and landing to check that it returns.

On **Earth**, turn away from Boston after reaching the threshold, then turn back. The target should stay on the gold ring. If you reach the threshold on a regional detour, use **F8 → Resume map**. Boston should score once. Free Play and Scavenge end on contact. Time Attack continues until the clock runs out. See [Map scale](SCALE.md) for the difference between the displayed diameter and the ball’s size on the course.

## Travel, timing and replay

- **Regional travel.** Try **F8 → Commonwealth**, **F8 → Far Harbor** and **F8 → Nuka-World** on consecutive trips. Look for the tumbling objects to cover and reveal each transition. A plain fade can appear if the custom menu is unavailable. Check size, score and control on arrival. Below 24 m, F8 offers **Scrap Yard**. At map sizes, **Resume map** returns from a region to the first landing for the current size.
- **Local travel.** Start at **0.18 m Tiny → Goodneighbor**. Approach the Third Rail and press **F2**. Press F2 inside to leave. At 9 m, check **Towns only** outside a town. At 650 m or larger, take an F8 regional detour and confirm that F2 blocks new entrances. Check the [route list](LOCATIONS.md) for limits and exits.
- **Escape away from a map.** Hold **F7** for at least one second and release it. From Scrap Yard or below 9 m, expect Starlight Drive-In. Stay near its landing and repeat to reach the open yard. From 9 m outside the yard, the long release takes you directly to Scrap Yard. A long release while on a map stays on that map.
- **Time Attack.** Leave the F6 question open for a few seconds, then decline. Repeat with F8 and **Keep rolling**. Check that the clock excludes time spent choosing and transferring. Finish 180 seconds of active play, dismiss the result and repeat at the same starting size. The session best should survive the restart. An early exit through F6 shows the result without setting a new best.
- **Scavenge.** Outside the yard and miniature maps, try an eligible loose item in the Commonwealth. Check the inventory after the round. Owned, quest or unsupported items can be skipped. On the miniature maps, the original Commonwealth buildings stay in place.

Take any result screenshots yourself. The game does not capture or upload them. After dismissing a normal result, press **Enter** to replay or **F6** to confirm a return to the main menu. Quit Fallout 4 completely before switching profiles. If a transfer fails or the display stays dark, quit without saving.

## Offline checks

The **Source ZIP** includes `docs/BUILD.md` and the scripts below. Run `build_all.py` first. Use `build_all.py --verify-only` with the same inputs to repeat the checks against an existing build. The Full game ZIP contains the compiled scripts and player guides. The test programs run from the source tree.

| Source files | Coverage |
| --- | --- |
| `test/test_harbor_survey.py` and `test/test_harbor_catalog.py` | Placement filters, rotations, water levels, shoreline clipping, model names and building footprints. Add `--local` to the survey test to compare a built cache with the installed game. |
| `test/test_ground_scale.py` | Street materials, texture registration, mipmaps and fitted UV repeat distances on the exported meshes |
| `test/test_ground_edges.py` | Slopes, triangle coverage, intact shore and lot edges, common lighting coordinates and opaque vertex colors |
| `test/ground_anchors.py` | Active vehicle and road dimensions and all 48 wheel contacts at six shared sites, with a stacked interchange and open water as controls |
| `test/test_drive_pex.py` | Acceleration, braking, reversal, steering, key releases between updates, camera-independent heading, raised deck heights, jump and bounds |
| `test/test_lod_tables.py` | Near and distant building references, ownership and initial visibility in a synthetic yard plugin |
| `tools/lot_titles.py --check` and `test/test_lot_grid.py --pex build/Arcade/Scripts/ScrapRollLots.pex` | Lot titles, detail pairs and compiled contact queries against the two surveyed boards |
| `test/yard_lots.py` | Idle starts, swept contacts, duplicate prevention, mounting, detail changes, region detours and cleanup |
| `test/mechanics.py` and `test/motion.py` | Menus, growth thresholds, Boston, steering response, long objects, scoring, clock and replay using simulated engine calls |
| `test/static_pickups.py` | Size and ownership checks, temporary removal and restoration of reviewed world references |
| `test/test_regions.py` and `travel/verify_routes.py` | F8 destinations, optional region lists, route checks and failure handling |
| `test/hud_units.py` and `test/district_labels.py` | Displayed units and pickup labels using compiled Papyrus and simulated names |

These tests can catch a wrong lot ID, a misplaced contact or a second score. Check the actual game for clipping, frame rate, script scheduling, controls and loading transitions.

## Earlier gameplay checks

These samples came from isolated sessions on Fallout 4 1.11.240.0 with F4SE 0.7.9 and new characters. They predate the three maps and keyboard steering. The earlier course used Scrap Yard through the Boston finish. Use the current map menu above when testing the new route.

| Earlier run | Observation |
| --- | --- |
| Free Play from 18 cm | Boston became available at 28.22 km after 534 pickups. Taking it ended the run at **29.20 km after 535 pickups** in 26 minutes 7 seconds. |
| Three-minute Time Attack from 18 cm | 117 pickups and a final diameter of 1.69 m |
| Three-minute Time Attack from 16 km | 25 pickups and a final diameter of 36.48 km. Boston scored on pickup 12. The next 13 items still counted. |
| Diamond City Market | The stadium gate opened and F2 reached the market. One billiard ball raised the diameter from 18 cm to 19.58 cm. A long F7 release moved that ball to Starlight. |
| French installation | Menu text stayed in English. Pickup labels included *Boule numéro huit* and *Centre-ville*. Korean labels were checked with simulated inputs only. |

The earlier yard run averaged 59.67 fps across 276 measurement intervals at 1024×576 on the low preset. Separate short runs at Boston Common averaged 30.92 fps from 18 cm and 44.73 fps from 650 m at 1440×810. The intervals include test-driver overhead. These figures describe the old course on one machine and cannot predict performance on the new maps.

## Limits

- Walls and uneven ground can push the camera toward the player. Long objects can obscure the view or separate the hands from the ball. Tap F7 to recenter.
- Dense outdoor scenes can delay visible attachments. Accepted contacts can count before their models appear. Check the result after the round.
- The original world retains its collision and most of its scenery. A few reviewed placements can disappear temporarily. See [Profiles and saves](../travel/SAFETY.md) before testing cleanup.
- Earlier tests occasionally stalled during an interior return or a second large-ball start. Report the route and whether the HUD returned if this happens again.

[Back to the player guide](../README.md) · [Travel and landings](LOCATIONS.md) · [Map scale](SCALE.md)
