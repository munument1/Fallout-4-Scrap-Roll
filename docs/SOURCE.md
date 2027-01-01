# Collector source map

Run [collector/check.py](../collector/check.py) from the root. The prototype builds from the files in this checkout and the [external game inputs](BUILD.md). The old maps, route menus, soundtrack, quest rewrites, frame-callback experiment and actor cloning code are kept in [the previous branch](https://github.com/munument1/Fallout-4-Scrap-Roll/tree/156d15606514e7b238c83f1c89500acf1e93b10b).

| Area | Start here | Scope at handoff |
|---|---|---|
| ESP and archives | [buildkit.py](../collector/buildkit.py), [pack_ba2.py](../tools/pack_ba2.py) | Local IDs 0x800–0xFFF. One ESL-flagged ESP and two BA2 files. Archive decode and byte comparison. |
| Equipment | [gear.py](../collector/gear.py), [costume.py](../wear/costume.py) | Custom short melee controller, party hat with the character's face, brass Star Token (probe only). Hat uses slots 30 and 46. The installed HEAD rest transform is read at build time. |
| Drop collision | [gear_physics.py](../collector/gear_physics.py) | Experimental convex payload writer. No game test. These payloads are disconnected from the diagnostic. |
| Ball movement | [follow.hpp](../native/src/follow.hpp), [main.cpp](../native/src/main.cpp), [follower.py](../collector/follower.py) | F4SE plugin for 1.11.240, 1.10.984 and 1.10.163 (the last two untested). Shows the ball while weapon 0x801 is equipped, places and rolls it every frame, senses floor and walls. `follow.hpp` has no engine types and is checked by [follow_test.cpp](../native/src/follow_test.cpp). |
| Ball skins | [skins.py](../collector/skins.py), [gear.py](../collector/gear.py) | The pictures round the ball, one mesh and material for each, and the workbench records. The plugin swaps the ball when the keyword on the weapon changes. |
| Collecting | [collect.hpp](../native/src/collect.hpp), [layer.hpp](../native/src/layer.hpp), [SRCCollector.psc](../papyrus/SRCCollector.psc) | Finds, filters and shows loose things. The script moves them into the hold, asks what to do with them, pays the caps and changes the hat. |
| Hands | [reach.hpp](../native/src/reach.hpp), [arms.hpp](../native/src/arms.hpp) | Lays both hands on the ball in third person. The math has offline checks. |
| Launch cutscene | [scene.hpp](../native/src/scene.hpp), [keeper.py](../collector/keeper.py) | The Star Keeper: an NPC with the looks of the base game's Father, his hat, the night sky with a rainbow, the star, two lights. Records 0x850–0x859. The plugin moves the camera, draws him on a stage above the player and makes the smile, the laugh and the thumbs-up. The script fetches him and pays the tokens. |
| Ball and display | [shell.py](../collector/shell.py), [contact.py](../tools/contact.py), [plain.py](../tools/plain.py) | Plain orange sphere with radius 64 game units, about 1.83 m across. Helpers for a hidden cargo container and twenty visual slots. |
| Candidate lists | [catalog.py](../collector/catalog.py), [master reader](../extensions/catalog.py) | Positive selection from locally installed master records. No live contact or inventory mutation. |
| Offering | [sky.py](../collector/sky.py), [shutters.py](../tools/shutters.py) | Original Star Keeper figure, hat, thumbs-up, star token. The script-free 1280 × 720 SWF has 4.2 seconds of action at 60 fps and a blank tail. |
| Reproduction | [SRCProbe.psc](../test/collect/SRCProbe.psc), [fixture.py](../test/collect/fixture.py) | The only compiled Papyrus script is an experiment. The old 160-socket fixtures are generated directly for comparison. |
| Inspection | [inspect_sky.py](../test/collect/inspect_sky.py), [lightbox.py](../test/collect/lightbox.py) | Decode original SWF bytes and review the timeline. Optional local stills never enter the build. |

The [original materials](../art/PROVENANCE.md) include matched diffuse, normal and specular artwork. [Shared material inputs](../art/shared/prompts.json) travel with this checkout. Generated game binaries, local logs, captures, profiles, original game data, third-party tools and editor caches are excluded.

## Local record IDs

Use `Game.GetFormFromFile(localID, "ScrapRollCollector.esp")`. The runtime light-plugin prefix varies with load order. Never hard-code the displayed FE prefix.

| ID | Record | State |
|---|---|---|
| 800 | SRCCollector quest | Probe script only |
| 801 / 802 / 803 / 804 | Weapon / hat / armor addon / token | Probe records. The follow package has no token |
| 810 / 811 / 812 | Ball / carrier / reference frame | Probe and display helpers only. The follow package shows `Ball.nif` from the plugin and needs no ball record. |
| 813 / 814 / 815 | Cargo hold / its room / the hold placed there | Follow package. What the ball carries, kept by the game's saves |
| 816 / 817 / 818 / 819 | Question / its answer / two notices | Follow package |
| 820–825, 830–835, 871–875, 879–87D, 880–885 | Ball skins / their keywords / loose mods / material swaps / recipes | Follow package. The plugin reads the keyword on the equipped weapon |
| 82C / 82D | Attach point "Ball Skin" / weapon association | Follow package |
| 840–847 | Eight candidate FormLists | 840, 841 and 842 are in the follow package, the rest are checked in memory only |
| 900–913 / 920–933 | Twenty ARTO and RFCT pairs | Checked in memory only |

### Candidate counts on the reference installation

| Hex | Forms | Role |
|---|---:|---|
| 840 | 2,736 | Ground misc and loose mods |
| 841 | 755 | Other ordinary items |
| 842 | 161 | Generic loot container bases |
| 843 | 502 | Enemy search candidates including leveled entries |
| 844 | 2,699 | Excluded inventory |
| 845 | 26 | Candidate enemy factions |
| 846 | 440 | Filtered enemy actor bases |
| 847 | 15 | Actor-type keywords for searches |

Each count measures base records. A single base can have many placed references. Unknown entries receive no automatic approval. Entries in 843 or 847 alone never authorize collection. Reference ownership, workshop links, locks, quest reservation, companions, scripted behavior, death and the resolved enemy base need separate live checks. Re-evaluate before transfer. Leaving a source unchanged is the safe outcome on uncertainty.

## Implementation order after the movement test

Steps 1, 2 and the workbench part of 5 are done. The current order is in [NEXT_TASK](NEXT_TASK.ko.md).

1. Connect the rest of the weapon lifecycle. The plugin already shows and hides the ball. Save displaced headgear, restore it when appropriate and handle power armor, switching, cell changes and reload. The hat must not replace the body outfit.
2. Add bounded contact sampling from `Follower::touches`, which uses the centre the player sees, and preserve the actual item instances and their modifications in a separate cargo store. Visible props can be capped without discarding cargo. Keep large or long objects visible and never rewrite a master item's model path.
3. Add an opt-in MCM setting for locked containers. Leave the lock state unchanged. Use only eligible loose items and contents. Do not drain player storage or flatten an entire source inventory with a blanket remove.
4. Permit only already dead ordinary hostiles after validating their resolved actor base, factions and current state. Skip quests, named and protected actors, children, important NPCs, teammates and living actors. Test the body and loot as a single transaction. No live clone or kill operation is needed.
5. Verify complete deposit, cancellation, restricted items, save/load and repeat input before adding irreversible offerings. Award once for confirmed cargo after the camera returns. Restore the camera on interruption. The ball keeps one size.
6. Decide the actual bindings, prices, size tiers, capacity and supported mod-added items during testing. None of those values are approved defaults in this checkpoint.
