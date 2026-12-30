# Testing Scrap Roll

Use the [installation steps](../README.md) and a [dedicated Mod Organizer 2 profile](../travel/SAFETY.md) with its own INI files and saves. Enable the Full package, Fallout 4 with all six expansions and the matching F4SE scripts. Disable other mods and autosaves. Launch F4SE through MO2 and choose **New Game** for each session. Keep campaign saves out of this profile.

The following checks describe expected behavior for the seven miniature maps and the full-size game worlds. Record the game and F4SE versions, starting size, mode, landing and last action when reporting an issue.

## Quick checks in the game

Use only the distributed `ScrapRoll.esp`, `ScrapRoll - Main.ba2` and `ScrapRoll - Textures.ba2` for the mod. Make sure no files from an older build override these in the profile. The on-location video and screenshots were captured during development, before the final plugin merge and archive conversion.

1. Verify the mirror shortcut, two unlocked passages, no active radroaches and no indoor start via F6.
2. Check that the hat prompt appears when you approach, disappears when you step away and returns when you come back. Wear the hat with E or leave it beside the lift.
3. At the surface, watch for the ball prompt. Step out of range and back. Check that **E** or **Enter** by the orange ball opens setup. Check **F6** if the ball is missing.
4. Choose **Free Play → 0.18 m Tiny → Here** outside Vault 111. Roll toward a nearby small item. Check the name, diameter and count. Up to eight small Fallout 4 extras can be scattered nearby. Waiting in one place should leave the same set. Moving several meters away should clear the extras behind you.
5. At **0.92 m**, check that all remaining starter pieces on the ground clear. Start at this size or larger to skip them. Check that a loose item already present in the world can still score once and return at cleanup in Free Play and Time Attack.
6. At **1.48 m**, steer over the stack of tires beside the Red Rocket price sign. Watch for each tire to register once. Pickups can arrive a little after you pass. Look for the localized tire name and check that uncollected tires stay in place. A turn around the stack should leave tires outside the ball's path alone.

| Input during a round | What to check |
| --- | --- |
| **Mouse** | Hold W and turn toward a landmark. The ball should follow your heading. Watch the right side of the screen for the control guide. |
| **W** and **S** | Walk or run forward, then reverse. Check that the feet alternate as the character pushes. |
| **A** and **D** | Strafe left and right. Watch for a side step while the ball stays ahead. |
| **Space** | Jump on clear ground. Check that the ball rises and settles with the pilot. |
| **F3** | Toggle the four-track instrumental playlist off and on. |
| **F4** | Toggle the green party hat while the pilot is visible. |
| **E** | Use a supported local route while ordinary interaction stays disabled. On a miniature map, expect a reminder to use F8. |
| **Tap F7** | Reset the camera. The view returns to third person, the pilot stays put and the clock keeps running. |
| **Hold F7 for at least one second, then release** | On a map, return to its landing with the same size and score. Elsewhere, use the escape checks below. |
| **F8** | Open region travel. **Keep rolling** closes the menu without moving. |
| **Enter** | End Free Play or Scavenge early. Dismiss the result and press Enter again to choose another round. |
| **F6** | Ask to return to the main menu. **No, keep playing** resumes the round. **Yes, end round** shows the result, then returns to the main menu after dismissal. |

For a long object, choose **More sizes → 1.48 m Long tools → Scrap Yard**. Roll a broom through a complete turn. The handle should lift the center when it reaches the ground. At **6.50 m Timber**, collect several trees and try a short F7 tap. Watch for a clear view of the ball after the camera resets.

## Check people and creatures

1. Choose **Free Play → 2.90 m People → Goodneighbor**. Follow the street toward the market. The People start places you in the street. Entering with E still brings you to the gate. Residents move during the day. Give the area time to load, move away from the wall and tap **F7** if the view is tight.
2. Roll across a resident. Check the localized name, one increase in count and the visible character. Turn slowly to check that the attachment rolls over instead of remaining upright. Ordinary idle motions can still play.
3. Roll a passenger onto the top or side of the ball. Stop and use **F8** to travel to Far Harbor, then Nuka-World, then the Commonwealth. Before rolling again, check that the passenger stays on the same side relative to your pilot. The score and diameter should also stay the same.
4. In separate rounds, approach an ordinary radroach at **0.92 m** and a mole rat at **1.72 m**. Compare a pass just below each threshold. An oversized variant can require a larger ball. A jumping ball should clear a creature if it never touches it.
5. Finish with **F6** and return to the main menu. Never save or load a campaign during this check.

## Check the seven maps

Choose **Free Play → 2.90 m People → Scrap Yard**. This is the largest start. Roll through props and vehicles until the ball reaches **24 m**. Watch the closing circle, then wait for the landing to finish. Stay still and check that the score is steady.

| Region | Building lots | Terrain groups |
| --- | --- | --- |
| Commonwealth | Boston Streets · 963 | Greater Boston · 160 |
| Far Harbor | Far Harbor · 239 | The Island · 51 |
| Nuka-World | Nuka-Town · 267 | Nuka-World · 34 |

1. On **Boston Streets**, approach the skyline from the harbor. Check the double deck at Mass Bay Medical Center, the ballpark and the highway ramps on the northwestern ridge. Back away and approach the same building. Expect a single building through the detail change and a single score when it comes up. Its copy on the ball can outlast smaller pickups.
2. Clear a recognizable lot and note the counter. Use **F8** to visit both expansions. Roll through a building on each. Return via **F8 → Commonwealth**. Check that the first lot is still gone, the Boston counter is unchanged and the ball has kept its size. Use **Resume map** to return to the current region’s landing.
3. Follow the direction and distance on the display. The building stage stays open until every lot in that region is collected, even above **650 m**. On the terrain stage, try the shore, a road or a hill. They should lift together within the same group. Return to an empty space to check for a second score.
4. A cleared expansion points back to the Commonwealth. It can be left unfinished. The move to **Earth** requires all 963 Boston lots, all 160 Greater Boston groups and a diameter of at least **16 km**.
5. Collect city centers on **Earth**. At **28.12 km**, turn away from Boston and back. The target should stay on the gold ring. Boston scores once. Contact ends Free Play and Scavenge. Time Attack runs to zero. See [Map scale](SCALE.md) for the displayed diameter and the ball’s size on each course.
6. After a completed round, start again. Confirm that progress has reset and collected groups are back.

## Travel, timing and replay

- **Regional travel.** Try **F8 → Commonwealth**, **F8 → Far Harbor** and **F8 → Nuka-World** on consecutive trips. Look for the tumbling objects to cover and reveal each transition. A plain fade can appear if the custom menu is unavailable. Check size, score and control on arrival. Below 24 m, F8 offers **Scrap Yard**. From 24 m, each region has its own course.
- **Local travel.** Start at **0.18 m Tiny → Goodneighbor**. Press **E** at The Third Rail door or its landing. Press **E** anywhere inside to leave. Back in town, return to the arrival point or a supported gate and press **E** to reach Starlight Drive-In.
- **Door limits.** Repeat at **2.90 m**. Press **E** at The Third Rail. Expect a size warning and no trip out of town. Check that pressing **E** away from a gate, landing or door keeps you in town. At 9 m, check **Towns only** outside a town. See the [route list](LOCATIONS.md) for limits and exits.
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
| `test/test_shell_streets.py` | Dimensions, UVs, opposing edge pairs, exposed depth and pointed bases for 24 torn terrain models |
| `test/test_drive_pex.py` | Native character movement, mouse heading, raised deck heights, jump and bounds |
| `test/test_lod_tables.py` | Near and distant building references, ownership and initial visibility in a synthetic yard plugin |
| `tools/lot_titles.py --check` and `test/test_lot_grid.py --pex build/Arcade/Scripts/ScrapRollLots.pex` | Lot titles, detail pairs and compiled contact queries against all six collection maps |
| `test/yard_lots.py` | Idle starts, swept contacts, duplicate prevention, mounting, detail changes, region detours and cleanup |
| `test/mechanics.py` and `test/motion.py` | Menus, growth thresholds, Boston, steering response, long objects, scoring, clock and replay using simulated engine calls |
| `test/static_pickups.py` | Size and ownership checks, temporary removal and restoration of reviewed world references |
| `test/test_regions.py` and `travel/verify_routes.py` | F8 destinations, optional region lists, route checks and failure handling |
| `test/hud_units.py` and `test/district_labels.py` | Displayed units and pickup labels using compiled Papyrus and simulated names |

These tests can catch a wrong lot ID, a misplaced contact or a second score. Check the actual game for clipping, frame rate, script scheduling, controls and loading transitions.

## Interpreting the checks

Keep a separate record for live runs and offline script checks. For a live run, save a screenshot at each landing, before and after a detour, and at the result screen. Include the course count, resolution and graphics preset. A completed sweep in a simulated engine checks the scoring rules. Reaching the same result in the game also depends on the engine loading the map and processing input.

## Limits

- Walls and uneven ground can push the camera toward the player. Long objects can obscure the view or separate the hands from the ball. Tap F7 to recenter.
- Dense outdoor scenes can delay visible attachments. Accepted contacts can count before their models appear. Check the result after the round.
- The original world retains its collision and most of its scenery. A few reviewed placements can disappear temporarily. See [Profiles and saves](../travel/SAFETY.md) before testing cleanup.
- Earlier tests occasionally stalled during an interior return or a second large-ball start. Report the route and whether the HUD returned if this happens again.

[Back to the player guide](../README.md) · [Travel and landings](LOCATIONS.md) · [Map scale](SCALE.md)
