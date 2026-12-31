# Scrap Roll

> **Looking for the campaign scavenging prototype?** [Scrap Roll Collector](https://github.com/munument1/Fallout-4-Scrap-Roll/tree/wip/collector) has its own [build instructions](https://github.com/munument1/Fallout-4-Scrap-Roll/blob/wip/collector/docs/BUILD.md), [work log](https://github.com/munument1/Fallout-4-Scrap-Roll/blob/wip/collector/WORKLOG.md) and [한국어 개발 인계](https://github.com/munument1/Fallout-4-Scrap-Roll/blob/wip/collector/docs/HANDOFF.ko.md). It is an unfinished equipment test. The guide below covers the earlier dedicated arcade version.

**[Build from source](docs/BUILD.md) · [Add a region](docs/REGIONS.md) · [Development log](WORKLOG.md) · [GPL-3.0-only](LICENSE.txt)**

This repository contains the development build. Start with the [build instructions](docs/BUILD.md) for a source checkout. The player instructions below assume a built Full archive. The board builder resolves meshes, materials and world measurements against your own installation. The first location choice, **Here**, starts on the current map. Outdoor starter items stop at 92 cm. The largest starting ball is 2.90 m. While rolling, press **E** at a supported entrance. A door that is too small leaves you where you are. Hold **F7** and release it to escape if you get stuck. Each region has a building course and a terrain course. Residents, wildlife and robots can ride on the ball. Travel keeps the attachment and pickup count. The compiled scripts cleared all 1,714 groups with simulated movement. Live course testing continues.

**A dedicated game for Mod Organizer 2 · Fallout 4 · Windows · Keyboard and mouse**

Pick an orange ball between 18 cm and 2.90 m across outside Vault 111. Catch a broom and watch its handle lift the ball with each turn. Work your way up to cars, city blocks and harbor islands. Clear Boston Streets, then Greater Boston. When you reach **28.12 km** on Earth, roll through the gold ring to collect Boston.

**Start every session with a clean, dedicated Mod Organizer 2 (MO2) profile and choose New Game.** Give the profile its own INI files and saves. Never load a campaign save here. Changes to quests, gates and events can persist in a save. Read [Profiles and saves](travel/SAFETY.md) before starting.

## Install

1. Use Fallout 4 for Steam on Windows and the matching Fallout 4 Script Extender (F4SE), including its Papyrus scripts. The reference versions are Fallout 4 1.11.240.0 and F4SE 0.7.9. No extra native DLL or Address Library is required.
2. Enable profile-specific INIs and saves in MO2. Turn off autosaves and disable all other mods. Keep the stock camera and HUD settings, combined meshes and precomputed visibility enabled.
3. Install **ScrapRoll-0.1.0-Full.zip** as one mod. Replace any earlier development copy completely. Old loose scripts can override the new archives.
4. Enable **ScrapRoll.esp** after the official game files. This is the only plugin. It uses one regular slot. Keep the two BA2 archives beside it with their original names.
5. Launch **f4se_loader.exe** from this profile in MO2 and choose **New Game**. Fallout 4 can save during the introduction even with routine autosaves off. Leave those saves in this profile.

| File | Contents |
| --- | --- |
| ScrapRoll.esp | Gameplay, travel, costume, maps and pickup catalog |
| ScrapRoll - Main.ba2 | Models, materials, scripts, poses, interface and music |
| ScrapRoll - Textures.ba2 | Textures and mipmaps |

**All six expansions are required.** Enable Automatron, Wasteland Workshop, Far Harbor, Contraptions Workshop, Vault-Tec Workshop and Nuka-World.

## First run

**New Game** skips from character creation to Vault 111. The optional green party hat is beside the lift. At the orange ball outside, press **E** or **Enter** to choose your mode, diameter and starting area.

The pilot stays at **17% of normal size**. Holster your weapon for the **two-handed pushing pose**.

Choose **Free Play → 0.18 m Tiny → Here** to start on the hillside outside Vault 111. Try **2.90 m People → Goodneighbor** for a crowded street. **Scrap Yard** is an optional practice area.

**Here** normally starts where you stand. When you replay from a miniature map, it returns you to your original setup location.

## Controls

| Key | Action |
| --- | --- |
| W | Accelerate forward. Release to coast to a stop |
| S | Release W and hold S to brake, then reverse. Hold W and S together to brake without reversing |
| A / D | Steer left or right, even when stopped |
| Mouse | Orbit the third-person camera independently of steering |
| Space | Jump. Height grows with the ball outdoors and drops in small rooms |
| E while rolling | Use a supported local entrance or exit. On a miniature map, E points you to F8 |
| F3 | Toggle the original soundtrack |
| F4 | Toggle the green party hat while rolling. You keep your character's face and clothes |
| F6 | Ask to end the round and return to the main menu. While idle outside the vault, summon a missing ball |
| Tap F7 | Recenter the camera and clear steering input while the clock keeps running |
| Hold F7 for at least one second, then release | Return to the map landing or escape to open ground |
| F8 | Travel between regions, return to Scrap Yard or resume the map for your size |
| Enter | Finish Free Play or Scavenge early, or set up another round after dismissing the result |

Large balls take longer to turn. Brake before a sharp corner. If a menu interrupts your movement, release the keys and press them again when the round resumes.

The upper-left display shows diameter, time, pickup count and the last pickup. On a city or regional map, the third line shows your progress and directions toward a remaining pickup. Directions follow the ball's heading, even when you look around. Brief notifications cover times when the tutorial display is busy. Controls and prompts are in English. Pickup names use your game language where available. Scavenge checks an object's own name first, then a translated category or an English fallback.

## Modes

- **Free Play** has no time limit. Collect Boston to finish or press **Enter** to stop early.
- **Time Attack** lasts 180 seconds of active play. The F6 question, F8 menu and transfers pause the clock. Street loading fades also pause it. Contacts accepted before zero count even if the models are waiting to attach. Boston scores once, then you can keep rolling. Only full rounds qualify for a session best at that starting diameter.
- **Scavenge** adds eligible loose items from the world to your inventory. They stay with this character between rounds. Starter clutter, Scrap Yard and the miniature maps award points only.

## From Boston Streets to Earth

Above **12 m**, the **MAP** ratio shows how much distance one course meter represents. At 1,000 m the display switches to kilometers. Size and score carry over when the view closes around your ball. The last building and the last region each unlock the next map.

| Milestone | Where to roll |
| --- | --- |
| 24 m | **Boston Streets** opens. Clear all **963** building lots and landmarks. Streets stay in place |
| All lots and 650 m | **Greater Boston** opens. Pick up all **160** regions. A single contact can lift the roads, hills and buildings of an entire district |
| All regions and 16 km | **Earth** opens. Collect city centers and look for the gold ring on the northeast coast of the United States |
| 28.12 km | **BOSTON Ready**. Follow the directions on the display and roll over the city outline inside the ring. If you miss it, turn back |

Each lot scores once per round, even if its buildings change detail as you approach. A miniature of the lot can ride on your ball. The next round restores every map. See the [map scale guide](docs/SCALE.md) for the Boston measurement and how the regions fit together.

## Local travel with E and region travel with F8

**F8** opens the region menu. Below 24 m, visit Starlight Drive-In, Far Harbor, Nuka-Town USA or the Scrap Yard. From 24 m, each world has its own pair of collection maps. Choose **Resume map** to return to your current world. Choose **Keep rolling** to close the menu without moving.

| F8 world | Buildings at 24 m | Regions after every building and 650 m |
|---|---|---|
| Commonwealth | Boston Streets · 963 | Greater Boston · 160 |
| Far Harbor | Far Harbor · 239 | The Island · 51 |
| Nuka-World | Nuka-Town USA · 267 | Nuka-World · 34 |

Cleared targets stay gone when you switch worlds. You keep your diameter, score and each world's progress. A large ball must still clear the buildings in a new world. The two DLC trips are optional. Return to **Commonwealth** to finish the route to Earth.

**Press E** at a supported room door, town entrance or nearby landing. While rolling, E uses Scrap Roll routes. Normal interaction and fast travel are disabled. If the ball is too large for the door, you stay in place. Room limits range from 0.80 to 1.60 m. At 9 m the HUD shows **Towns only**. At 650 m new local entrances close.

To leave a town, press **E** at its arrival point or a supported gate. Inside a listed room, Scrap Yard, the Institute or Nuka-Town Market, press **E** anywhere to leave. Exits have no size limit. On miniature maps, use **F8**.

The [travel guide](docs/LOCATIONS.md) lists every start, supported door and size limit. Custom builds can add [more regions](docs/REGIONS.md) to F8.

## View or escape

**Tap F7** if a wall pushes the camera into the ball or if the ball keeps turning after you release a key. The view briefly switches to first person, then returns to third person. If you are still stuck, **hold F7 for at least one second and release it**.

- On a miniature map you return to its landing.
- Elsewhere, a ball of 9 m or more goes to Scrap Yard. Smaller balls and balls leaving the yard go to Starlight Drive-In. Hold and release F7 again near that landing to reach Scrap Yard.

Wait for the destination and HUD to appear before pressing another key. Tight rooms and uneven ground can still clip the camera or ball. A temporary perk and ghost protection reduce the risk of combat. Scripted encounters can still start, and enemies may attack if protection lapses.

## How collection works

**The first 92 cm.** In the Commonwealth and other full-size outdoor locations, look around the ball for small items from Fallout 4. At most eight extras can be on the ground at once. A tiny ball can pick up a lighter or a baseball. As you grow, cups, tin cans and empty bottles join the mix. Travel to find fresh pieces. Any extras left on the ground disappear when you move about four to five meters away. At **0.92 m**, any extra pieces still on the ground clear and no more appear. Starting at 0.92 m or larger skips this help. Indoor rooms use their existing contents.

**Loose items.** All three modes can pick up eligible items already in the world. Free Play and Time Attack hide each one for the round and request its return at cleanup. In Scavenge it goes to your inventory. Roll directly over an item to collect it. The game checks recent movement so a pickup can register after the item has passed behind you. Owned items, quest items, blocked references and items outside the catalog stay in place.

**Street objects.** Try the tire stack near Red Rocket or look for carts, boxes and metal drums. Scrap Roll checks each placed reference and its base object against a list of 2,671 movable objects and 491 vehicles in the Commonwealth. The ball must be large enough and make contact. Only unowned objects qualify. They must be in sight or directly under the path you just walked outdoors. Destroyed objects and vehicles with an advanced damage stage stay put. These objects are borrowed in all three modes. They come back where the physics engine left them, so a stack may spread out. Most static scenery stays in place, including cars that belong to a combined mesh.

Choose from seven starting diameters and grow through 31 tiers. The largest start is **2.90 m People**. These examples include targets from the optional practice area.

| Diameter | Look for |
| --- | --- |
| 0.18 m | Lighters and baseballs |
| 0.92 m | Radroaches |
| 1.48 m | Brooms and other long tools |
| 1.72 m | Mole rats |
| 2.00 to 2.40 m | Chairs, cabinets and street lamps |
| 2.90 m | People |
| 3.50 m | Trees, rubble and sections of road |
| 4.50 to 6.50 m | Cars and dead trees |
| 9.00 m | Houses |
| 12.00 m | A large truck |

The game checks the path the ball travels between updates. Size, shape and growth tier affect what you can collect. Long handles and trunks can lift the ball. At small sizes the center shifts to keep the ball within reach of the pilot's hands. Sharp turns can still leave a gap or cover the fingers.

Scrap Yard can supply up to 16 practice targets at once. The shell holds up to 20 visible pieces, favoring large or long objects. Early pickups like pool balls shrink away as you grow through 32 to 46 cm. Older pieces settle into the ball in two steps. Their tips stay in view until the pieces retire. Your score stays intact. Doors and F8 travel keep the same side of the ball facing you. A passenger lying across the top stays there on arrival. Start rolling again to move them around the ball.

The smooth orange surface lasts until **9 m**. After that, smaller objects merge into a textured shell. Its 41 sizes run from radios and appliances to rooftops and coastlines. Look along the edge to see raised objects turn with the ball. The underlying collision stays round. A long item on an active attachment can still lift one side as it rolls.

**People and creatures.** Roll into a visible resident, animal or robot on a full-size map. Try Goodneighbor for people. Where the engine allows it, the actor rides on the ball directly. For a permanent resident or a trip across worlds, the game can use a temporary actor based on the same character and equipment. The source stays in its home world and is hidden for the round. The attachment turns with the ball. Idle movements, faces and equipment can vary. A busy street can take a few seconds to catch up with the score.

An actor can score only once per round. Passing through a door or using **F8** keeps the actor on the same patch of the ball. The usual size and visibility limits apply as the ball grows.

**Buildings and terrain.** The course uses miniature landmarks. Collecting a district leaves the corresponding Commonwealth location intact. Eight specific Commonwealth fixtures can temporarily disappear. From 1.48 m, try four speakers at Starlight and a drum each near Finch Farm and Greentop Nursery. From 3.50 m, try a tree at Sanctuary and another at Red Rocket. Each can score once per round. Transfers and cleanup request their return.

Of 244 built-in entries, 200 are loose junk candidates. The catalog maps 4,079 additional entries from 29,666 game and expansion records, with 2,701 distinct course model paths. Of those 4,079 entries, 599 qualify for Scavenge checks. The game checks each actual object before transferring it.

## Credits and testing

See the [test notes](docs/PLAYTEST.md) for what has been checked and how to reproduce it.

Scrap Roll by Party1Noodle features four original instrumentals, *Rollout*, *Cap Parade*, *Harbor Hop* and *Orbit Soda*. Made with Sound and OpenAI ImageGen. The source code is available under [GPL-3.0-only](LICENSE.txt).

The Commonwealth, Far Harbor and Nuka-World maps use terrain, water, region and placement records from the installed game. Original game models and textures stay in your game archives. Earth uses public-domain geography from Natural Earth. The Boston outline uses municipal boundaries from MassGIS (Bureau of Geographic Information), Commonwealth of Massachusetts EOTSS. See the [map sources](docs/SCALE.md).

## Finish safely

**To finish a round**, press **Enter** in Free Play or Scavenge, or let Time Attack reach zero. The result stays up for a screenshot. The game never captures or uploads one. Dismiss the result and press **Enter** again to choose the next round. A replay on the open yard floor starts where you finished, facing the center.

**To return to the main menu**, press **F6** during a round. **No, keep playing** resumes with your score and time intact. **Yes, end round** opens the final result. An early Time Attack result shows elapsed time and size. Dismiss the result to return to the main menu. After a normal result, press **F6** and choose **Yes, main menu**. You can also choose **Main Menu** on the mode screen.

**To close the game**, quit from the main menu or choose **Esc → Quit** from normal gameplay. Avoid saving during a round. Wait for Fallout 4 to close completely before switching MO2 profiles.

Each session uses a fresh character. To play the Fallout 4 campaign, select a different profile with all Scrap Roll files disabled and start a new game there. Never move saves between the two profiles.
