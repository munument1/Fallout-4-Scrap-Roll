# Scrap Roll development log

Dates use Korea Standard Time. [Start a checkout](README.md#resume-on-another-pc) · [한국어 인계](docs/HANDOFF.ko.md) · [Build](docs/BUILD.md) · [Next experiment](docs/PROBE.md)

## 2027-01-02 · Things leave the ground at once

- The user saw a delay when the ball took the drums at Starlight Drive-In. Measured in the game: a thing sticks in the frame of the touch, but the script took 114 to 149 ms to remove the original, so it was seen twice. The plugin now hides the original at the moment it sticks, and shows it again if the script refuses.
- The rest of the delay was the way it was filmed: the player was put on top of each thing and waited there. The yard is now crossed in straight runs, and the clean cars that nothing scraps were replaced.
- In one of the new recordings the player and the ball were gone for some frames while their shadow stayed. The game does that: with a wall behind the player its camera comes within about 27 units of the body, and it makes the player transparent. The user suspected as much. The ball hangs on the body and went along. It was only seen because the camera of the film stood elsewhere.
- The ball now stays. While the camera is that close, the parts of the body are hidden one by one, as in first person, and the body as a whole is not. With the back to a shed, 139 of 404 frames had no ball before and none of 403 has now. The first two attempts failed: the game does not do it in the camera's update, and the head alone is a poor measure, because a pushing player leans forward.
- [film/edit.py](film/edit.py) draws the trailer in three parts at the same time and joins them.
- Checked on 1.11.240: drums, pickup, load, emptying and tidying a settlement. All 19 things touched while tidying were taken and none stayed hidden. That test puts the player on top of each thing and missed two of them, as it has before. 1.10.163 and 1.10.984 are still untested.

## 2027-01-02 · A picture for the quest, and the trailer

- The user asked whether the quest needs an animation of its own. The game's are plain SWF files with white shapes, so one was drawn by a program: somebody in our hat pushes a ball of junk. The first version was loaded and stayed blank, because the file did not say that it is ActionScript 3.
- Filmed on the road through Sanctuary. In a settlement the ball leaves alone what was made while playing, so the props laid out for the film did not stick at first. The test build has a switch for that, and a camera beside or in front of the ball. Neither is in the build for players.
- The recording showed "Star Keeper, Talk" beside the player for a moment after a launch. He cannot be activated any more.
- [film/edit.py](film/edit.py) cuts the trailer to the bars of the song. The dialog of the launch stands in the one silent bar, and the ball takes off as the chorus comes back.
- [film/covers.py](film/covers.py) draws a cover for each of the ten songs, from our ball, hats and skins and models of the base game. [film/thumb.py](film/thumb.py) makes the thumbnail as the user described it: the hat and the ball in the middle, the player's face and Father's fading in from the sides.
- The user saw cars in the trailer that did not stick. Those two are clean pre-war cars (`1A6395`) put there for the film. Nothing in the game scraps them, so they are not on the list. Of the vehicles placed outdoors in the base game, 1,504 can be pushed and 1,458 of those have a recipe. 4,688 are fixed to the ground and stay, as decided, so that no precombine breaks.
- A release archive, page text and upload instructions are kept outside the repository. Nothing is published.

## 2027-01-02 · The first quest and its picture, and a ball that sank into the player

- Decision by the user: the first ball comes with a small quest that says to equip it, and the first time in the hand plays a picture like the launch. It is the launch the other way round: a star becomes the ball, the Star Keeper approves, and it falls down in front of the player.
- Filming showed the player's head and chest inside the ball. Since equipping draws the weapon, the raised arms stood in the way of the ray that looks for walls, so the ball was always held as if against one. The measured distance had said so (70.4 in place of 88) and was passed over, because the test only printed it. Now it fails.
- The Star Keeper could be fetched while looking to one side and then did so for the whole picture. He is turned to the front now, in both pictures.
- Photographs taken by the test during a picture kept the messages after it from the sheet, which looked like a fault of the mod. A recording of the window shows them all.

## 2027-01-02 · Equip to roll, songs, the first ball

- Decisions by the user: the ball is out as soon as it is equipped. The choice between launching and keeping comes when it is lowered by holding reload or taken out of the hand. Ten songs play while it rolls, with a switch in the MCM page. The first ball comes by itself on the surface after the vault.
- Also at the suggestion of the user: a lost ball can be made again at the chemistry station. The recipe shows only while the player has none. The parts are a proposal.
- The four songs of the arcade version stay and six were ordered from OpenAI Sound, with four sounds for the launch. A first set made by a program here was rejected. [Where they come from](audio/PROVENANCE.md)
- A question that opens while the key is still held costs the game the release of the key, and the next long press is ignored. It opens after the release now. Drawing again before the hands are down leaves them drawn for good, so "keep rolling" waits 0.9 s.
- The songs were silent at first. Six ways of encoding them, two folders and two ways of playing were tried before the cause was plain: the list of tracks named the first DLC as their owner instead of this plugin. The game says nothing about that. What found it was changing one thing at a time next to a piece of the base game. The package check catches it now.
- Two of the tests had misled. The song finder missed every song that began after the recording had, and the console refuses `set` with the number of a variable, so the first "switched off" had switched nothing off. Both are corrected and repeated.
- For the trailer, [film/PLAN.ko.md](film/PLAN.ko.md) has the structure. Five short scenes are drawn in Blender with models read from the installed game. Those models stay out of this project, by [film/vanilla.py](film/vanilla.py).

## 2027-01-02 · Bodies without a limit, robbing the living, scenery and settlements

- Decisions by the user: emptying the ball also takes what the bodies carry, there is no limit on their number, big creatures, settlers and turrets stick too, and a body is worth caps by its size. The prices are proposals. [Rules](docs/REWARDS.ko.md#시체-구현)
- The script keeps the bodies in an array, and those end at 128. Past that no more stick until the ball is emptied.
- Creatures and cars much larger than a man are shown smaller on the ball, or they cover the player. On the ground they have their own size.
- A turret that breaks down is hidden by the game, which lays a pile of wreckage there, as it does for somebody burnt to ashes. The pile sticks to the ball and the hidden actor goes along with it.
- Living enemies lose what they carry and stay alive. In power armor only the plates go. They keep their clothes: the game dressed them again within a second, and telling their kind to wear nothing was tried and dropped by the user.
- Scenery sticks when the game has a recipe to scrap it: movable things everywhere, fixed ones only inside the player's own settlement. What the player built or moved in workshop mode stays. Nothing is changed in a cell, the piece is only disabled, and what is merged into combined scenery cannot be found by the ball at all.
- Scenery cannot be kept in a container. The script's `AddItem` refuses it, and put there by the plugin it was gone after a load. Now the hold gets the scrap at once, and what it was before is a look kept in F4SE's part of the save.
- Quest things and what the game shows large (bobbleheads, magazines, some uniques) were left alone at first, because two runs ended in the graphics driver while bodies were put down. Both times a raider of a quest had carried the serum, and the same crash came from the console command alone, without the ball. Without screenshots neither crashes: the capture of the test tool, taken while the game draws the thing large, ends in the 2023 graphics driver of this machine. So it is not this mod.
- After that the user decided to have them picked up. They never stay on the ball. The moment it touches them, or a body or box that holds them, they go into the player's inventory, so a launch cannot lose them. Loose ones are activated as if by hand, so their own scripts notice. Living enemies who carry a quest thing are left alone until they are dead, and so are the bodies a quest watches.
- Settlers only go down for a while when somebody other than the player hits them. `IsDead(false)` counts those as dead and the script then refuses them, which left them shown on the ball for a moment. The plugin asks `IsDead(true)` now.
- A body that does not show up in time after a load is asked for again, up to six times.
- Legendary gear is never sold, by decision of the user. The game shows each legendary thing large when the player gets it and stands still until a button is pressed. Handed over before a launch, that held up the picture and the caps. So they wait in the hold, also those that bodies carry, and come to the player after the caps. Before things go into the workshop the player gets them first.
- Thirteen switches, kept in the save, with an MCM page. They work without MCM. The page itself has not been tried.

## 2027-01-01 · The dead stick to the ball

- Dead enemies stick when the ball touches them, up to twelve at a time, stiff and with arms and legs spread as in the game this bows to. That pose was the user's remark. What they carry stays on them. Emptying the ball puts them down one after the other on one heap; launching takes them along, and what they carry counts for the caps. That a body has no price of its own is a proposal. [Rules](docs/COLLECTION.ko.md#시체-붙이기)
- The body itself goes to the room the ball's things lie in, and the ball shows a copy. The list is kept by the script, so it is in the save. After a load every body is fetched for a moment far below the player to be copied again.
- Left alone: the living, companions, essential and unique people, quest bodies and carriers of quest things, settlers, turrets, and creatures with a radius above 140.
- Two ways the game broke down, both found and fixed. Copying a body along with its animation controllers crashed on a mirelurk hunter; they are taken off while the copy is made. And in three runs the game crashed when the ball was emptied after a change of region: the ball hangs in the player's body, so the game had noted the cloth of a copied body as the player's, without holding on to it, and still used it after the copy was gone. A log of both lists showed the same address just before the crash. Copies have no cloth now.
- A first guess, that the animation still hung on the physics world of the last region, was wrong. A body in the holding room has no animation at all.
- A body put down hangs in the air as it was until its ragdoll is added to the world and given a push.
- The bones of a fresh copy have no places in the world yet. Until they were worked out from the parents, bodies stood on the ball instead of lying on it.
- With bodies on it the ball is held 14 units further away, or arms and legs reach into the player.
- [Measured](docs/FOLLOW.md#줍기와-비우기) on 1.11.240 only.

## 2027-01-01 · Caps instead of tokens, the workshop, and skins

- Decisions by the user: no Star Tokens, no ball sizes, no buffs. Launching pays in caps what a trader would pay, and charisma counts. Inside the player's own settlement the other choice is the workshop instead of the inventory. Skins are made for caps at the weapons workbench. The choice of skins and their prices are proposals.
- The price comes from the game's own function (`game+0x6C9020` on 1.11.240, number 2208969, shared with 1.10.984), so perks and the upper limit are in it. The values are added up first and priced once. 1.10.163 gets the base game's sum without perks. Caps on the ball are paid back whole.
- A workshop counts as the player's when its script says so and he stands in its building area. Caps never go into it.
- [skins.py](collector/skins.py) lays each motif on the ball by itself, so nothing is stretched towards the poles. A skin taken off comes back as a loose mod, and putting it on again is free. When the look changes, the things on the ball go over to the new one.
- The brass looked like yellow paint. Metal needs the base game's reflection and a dark ground colour.
- The workbench never showed our weapon, also not in the version before. Four trial weapons side by side showed why: it shows the first-person model when there is one, and ours was empty. There is none now, and the plugin empties the hand in first person too. A missing preview transform and a record flag were two wrong guesses before that.
- The token record of the first probe stays in the source for the recorded checkpoint and is not in the package.
- [Measured](docs/FOLLOW.md#줍기와-비우기) on 1.11.240 only.

## 2027-01-01 · Nothing is left out on the ball

- Everything collected now stays on the ball, one copy for every thing. Before, the oldest disappeared after 60 and only three of a kind were shown after a load. Ammunition and caps are shown as one for every twelve. User decision: the mod is small in scale now, so nothing needs to be dropped.
- Later things lie on top of earlier ones. The layer grows to 20 units at the most, because the player walks 24 behind the ball.
- A check without the game found that after a load everything had lain on a single line around the ball. Height and angle both came from the golden ratio. They have ratios of their own now.
- Not drawing what is buried was tried and taken out: 69 of 1,024 things qualified and nothing got faster.
- The same tests showed the Star Keeper with a hand before his face: the picture had caught him in the middle of a cough and held that. Both his arms hang down first now, whatever he was doing.
- [Measured](docs/FOLLOW.md#줍기와-비우기) with up to 1,024 things on 1.11.240.

## 2027-01-01 · The launch gets its cutscene

- Sending the ball up now shows the Star Keeper: the base game's Father in 3D, by template, with a cylinder hat of our own in the spirit of a certain King. Night sky, rainbow, a laugh, one thumbs-up, the ball becomes a star. About 9.6 seconds, and a key skips it. [What it does](docs/REWARDS.ko.md#쏘아올리기-컷신-구현)
- The engine drew neither the ball nor the sky 6,000 units above the player. At 2,500 it does.
- In some interiors nothing of it was drawn at any height. The game keeps a list, made beforehand, of what can be seen from where, and does not draw the rest. The "always draw" flag of a node does not get past it. The list is switched off while the stage is up, through the code of the console command `TogglePreCulling`, and back on at the end or at a load.
- He was nearly black in many interiors. A light of the base game reached too short, and lights switched on up at the stage are not drawn in rooms with portals. The mod has two lights of its own now. The script switches them on beside the player, and the plugin lifts only their shine. The game ties a light to what stands near it, so he and the ball are tied to them by hand.
- Several times the test game ended before its main menu. Three of them were recorded, all at the same place: the game was drawing a menu while it had no screen to draw on yet (`Fallout4.exe+1B50BB3` on 1.11.240, a null render target). None of our code was in the call, and 2.8 to 3.9 GB of memory were free. At least two of them came while another program kept the whole CPU busy and the start took one to two minutes instead of ten seconds. Test runs now wait for a calm CPU and try again.
- A save made during the picture brought the free camera back with it and left the player looking at the sky. After such a load the plugin takes the camera down.
- An actor cannot be held in the air: moved, placed or translated there, he fell. He stands beside the player and the plugin draws only his body up there.
- Wild mole rats attacked him and pulled the player into combat. In the base game's captive faction he is left alone.
- The glow of an effect material is added on top and ignores the texture. A coloured glow needs its colour in both.
- His face stayed still whatever was written into it. The game moves a face only close to the camera or while talking; bit 0x100 in the face node's flags asks for it once, and has to be set every frame.
- The laughing idles of the base game belong to raiders and do not play on him. The plugin moves his back, head and jaw instead, and holds the rest of his pose, or he looks away.

## 2027-01-01 · The ball collects

- The wand in the hand is gone. In third person the plugin lays both hands on the ball and the party hat is worn with it. The hat worn before comes back.
- Loose junk, ammunition, aid, food, weapons and armor stick when the ball touches them. No key. A loot box stays where it is and only its contents come to the ball. Left alone: what has an owner, quest things, locked boxes, boxes that do not fill again, and things laid down in a settlement.
- The things themselves lie in a container of our own, so the game saves them. The plugin shows at most 60 copies and covers the ball again after a load.
- A tap of the reload key asks: up into the sky for points, 100 make a Star Token, or into the inventory. Caps are always returned.
- Four ball sizes as weapon mods at the base game's weapons workbench, paid with tokens. Points and prices are proposals.
- Measured on 1.11.240 only. [Table](docs/FOLLOW.md#줍기와-비우기). **1.10.984 and 1.10.163 are untested.**
- Lessons: the CELL group has to come last in the plugin or the placed container is an empty object. With a free camera the game undoes the arms but not the fingers, so there the body is left to the game. Recording the game through the test harness crashed it, still pictures do not. The console command `setownership` made no owner, so the owner test uses things that belong to somebody in the base game.
- The DLL no longer contains folder names of the PC it was built on, and packaging refuses one that does.
- Next: the launch cutscene with Father as the in-game model in a hat after the King's, bodies, taking the gear of living enemies, settlement cleanup, MCM.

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
