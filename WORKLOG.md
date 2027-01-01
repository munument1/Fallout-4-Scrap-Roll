# Scrap Roll development log

Dates use Korea Standard Time. [Start a checkout](README.md#resume-on-another-pc) · [한국어 인계](docs/HANDOFF.ko.md) · [Build](docs/BUILD.md) · [Next experiment](docs/PROBE.md)

## 2027-01-01 · The ball follows, moved by an F4SE plugin

- Dropped the planned `SRCFollow.psc`. [native/src](native/src) is an F4SE plugin that shows one ball while weapon 0x801 is equipped and places it every frame. One DLL targets 1.11.240, 1.10.984 and 1.10.163. **1.10.984 and 1.10.163 are untested**, their address tables were not available here.
- Measured in the private lab on 1.11.240: walking, sprinting, turning, stairs, first person, equipping, save and load, an interior, and contact with cans. [Figures and limits](docs/FOLLOW.md#게임-시험-결과).
- Four defects found in the game and fixed: the camera's own update never runs through its function table; a node above the bodies is placed but never drawn; the game hides the whole body in first person, and the ball with it; a level wall check took the upper steps of a staircase for a wall.
- Decisions by the user: the purpose is collecting junk and ordinary items quickly and with fun, and cleaning up settlements. Never break precombines. No jump-specific features. One MCM switch per category. Recorded in [COLLECTION.ko.md](docs/COLLECTION.ko.md). Point values and the handling of vehicles and bodies in [REWARDS.ko.md](docs/REWARDS.ko.md) are proposals.
- Nothing is collected yet. The party hat is not equipped automatically. Next: pick up loose junk and items on contact and keep them safely through weapon changes and saves.

## 2027-01-01 · First task on the next PC

- Added [the Korean copy-and-paste task](docs/NEXT_TASK.ko.md) and [repository instructions](AGENTS.md). The task keeps the failed diagnostic intact and describes how to measure and verify one rolling ball in a separate test.
- Documentation only. The last executable baseline remains [317ded5](https://github.com/munument1/Fallout-4-Scrap-Roll/commit/317ded5690c81c141eccd6a85f93d5450be7d7f2). No follow fix or new game session is claimed.

## 2027-01-01 · Cross-PC handoff

- Split Collector into `wip/collector` from [156d156](https://github.com/munument1/Fallout-4-Scrap-Roll/commit/156d15606514e7b238c83f1c89500acf1e93b10b). A shallow checkout contains only the new components, diagnostic and the shared sources and artwork they need. The previous branch keeps its original history, uncompleted travel changes and map assets.
- Removed two hidden prerequisites for a clean checkout. The hat verifier now checks newly generated material bytes, and the attachment test rebuilds its own ball and sockets. The shared brass artwork comes from this tree.
- Built in a clean Python environment with only NumPy and Pillow. The ESP, Main BA2 and Textures BA2 matched the three files in the December 31 game experiment byte for byte. The reference hashes and eight catalog counts are in [reference.json](test/collect/reference.json).
- Added the offline vector decoder and lightbox. Original materials and the Star Keeper are available without Fallout 4. The optional capture inputs remain local.
- The handoff verified the build and assets. The follow defect is still open. No new game session or playable release was produced for this handoff.

## 2026-12-31 · Direction change and engine probes

The project changed to an equippable scavenging tool for the campaign. Normal player scale, movement, combat, detection, story progression and world travel stay with Fallout 4. The old setup, timer, ending, board transitions and living-actor collection are retired from this branch.

| Evidence | Result |
|---|---|
| First in-game probe | The player had no REF_ATTACH_NODE. Equipment initialization ran too early. The moving character left the orange object behind. |
| Second in-game probe | Initializing the player before EquipTest produced the worn weapon and hat. Root, COM and Pelvis existed. Both direct and pivot attachments stayed at their old positions. [Recorded positions](test/collect/probe-motion.json) |
| Offline source checks | Original controller and coin, hat skin, orange core, shell and socket writers, eight catalog filters, and the Star Keeper SWF. The current movie decodes to 406 symbols and 973 frames including the blank tail. |
| Untested / pending | Moving contact, real inventory and corpse transfers, automatic gear lifecycle, MCM lock option, cinematics in game, token transactions, size changes and save recovery. |

Start with [the failed attachment experiment](docs/PROBE.md) and [source map](docs/SOURCE.md). Keep the failed baseline reproducible. Add a separate test for the next approach.

## Earlier arcade history

- [Movement and HUD checkpoint · 4e70b40](https://github.com/munument1/Fallout-4-Scrap-Roll/commit/4e70b408f670d43af4ed43c5dd4a8e4ef0c5b51c)
- [Four-start handoff and open arcade issues](https://github.com/munument1/Fallout-4-Scrap-Roll/blob/156d15606514e7b238c83f1c89500acf1e93b10b/docs/HANDOFF.md)
- [Earlier work log including art, regions and build history](https://github.com/munument1/Fallout-4-Scrap-Roll/blob/156d15606514e7b238c83f1c89500acf1e93b10b/WORKLOG.md)
