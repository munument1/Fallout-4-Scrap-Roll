# Scrap Roll

**[Build from source](docs/BUILD.md) · [Add a region](docs/REGIONS.md) · [Development log](WORKLOG.md) · [GPL-3.0-only](LICENSE.txt)**

This repository contains the development build. Start with the [build instructions](docs/BUILD.md) for a source checkout. The player instructions below assume a built Full archive. The board builder resolves meshes, materials and world measurements against your own installation. An in-game trial from 24 m in Boston Streets reached Greater Boston and Earth, collected Boston at 29.46 km and returned to the main menu. The full 18 cm route and release checks are in progress.

**A dedicated game for Mod Organizer 2 · Fallout 4 · Windows · Keyboard and mouse**

Start with an 18 cm orange ball outside Vault 111. Grow big enough to roll up a broom and watch the handle lift the ball with each turn. Keep rolling through cars, city blocks and harbor islands. At **28.12 km**, find the gold ring on Earth and roll up Boston.

**Start every session with a clean, dedicated Mod Organizer 2 (MO2) profile and choose New Game.** Give the profile its own INI files and saves. Never load a campaign save here. Changes to quests, gates and events can persist in a save. Read [Profiles and saves](travel/SAFETY.md) before starting.

## Install

1. Use Fallout 4 for Steam on Windows and the matching Fallout 4 Script Extender (F4SE), including its Papyrus scripts. The reference versions are Fallout 4 1.11.240.0 and F4SE 0.7.9. No extra native DLL or Address Library is required.
2. Enable profile-specific INIs and saves in MO2. Turn off autosaves and disable all other mods. Keep the stock camera and HUD settings, combined meshes and precomputed visibility enabled.
3. Install only **ScrapRoll-0.1.0-Full.zip** in MO2. All seven plugins and the pickup catalog are already at the Data level.
4. Check the plugin order and enable loose files. If needed, add these settings to the Archive section of the profile's Fallout4Custom.ini. Keep other settings intact.
5. Launch **f4se_loader.exe** from the Scrap Roll profile in MO2. Choose **New Game**. Fallout 4 can save during the introduction even with routine autosaves off. Leave those saves in this profile.

```ini
[Archive]
bInvalidateOlderFiles=1
sResourceDataDirsFinal=
```

| Order after the game files | Required plugins |
| --- | --- |
| First five | ScrapRollQuiet.esl, ScrapRollCostume.esl, ScrapRollArcade.esp, ScrapRollYard.esp, ScrapRoll.esp |
| Final two | ScrapRollExtras.esp, then ScrapRollAtlas.esp |

**All six expansions are required.** Enable Automatron, Wasteland Workshop, Far Harbor, Contraptions Workshop, Vault-Tec Workshop and Nuka-World. The high-resolution texture pack is optional. Keep both catalog plugins together and from the same build.

## First run

1. Confirm Nate or Nora at the mirror. Wait for the cryopod to open in Vault 111. Take your time here. The round clock starts later.
2. Turn right and press **E** to open the first sliding door. Go straight toward the exit. Scrap Roll opens two locked passage doors and disables the radroaches. The Cryolator case stays locked.
3. Take the **Pip-Boy** from the skeleton. Close the status screen with **Tab**, use the **Vault Door Controls** and wait for the gear door to clear the walkway.
4. Cross the bridge and go down the stairs. The optional green party hat is left of the lift gate. Press **E** or **Enter** beside it to take and wear it.
5. Wait for the lift gate to rise, step onto the lift and choose **Finished - Exit the Vault**. At the surface, approach the orange ball and press **E** or **Enter**. Choose a mode, starting diameter and location.

Holster your weapon for the **two-handed pushing pose**. The pilot stays at **17% of normal size** throughout the round, raising both hands at 36 cm. In third person, hold **W** to build speed and turn with **A** and **D**. Use the mouse to look around independently.

| Try this | Choose in Free Play |
| --- | --- |
| Start at the vault | 0.18 m Tiny → Here |
| Learn to turn on an open floor | 0.18 m Tiny → Scrap Yard |
| Feel a broom change the roll | More sizes → 1.48 m Long tools → Scrap Yard |
| Start with trees and rubble | 3.50 m Ground → Scrap Yard |
| Go downtown | 0.18 m Tiny → More places → Boston Common |
| Take the shortest route to Boston | More sizes → Map sizes → 16 km Earth → Atlantic approach |

**Here** normally starts where you stand. When you replay from a miniature map, it returns you to your original setup location.

## Controls

| Key | Action |
| --- | --- |
| E | Take the Pip-Boy, use vault controls, take the party hat or open setup beside the orange ball |
| W | Accelerate forward. Release to coast to a stop |
| S | Release W and hold S to brake, then reverse. Hold W and S together to brake without reversing |
| A / D | Steer left or right, even when stopped |
| Mouse | Orbit the third-person camera independently of steering |
| Space | Jump. Height grows with the ball outdoors and drops in small rooms |
| F2 | Use a supported local entrance or exit. On a miniature map, use F8 |
| F3 | Toggle the original soundtrack |
| F4 | Toggle the green party hat while rolling. You keep your character's face and clothes |
| F6 | Ask to end the round and return to the main menu. While idle outside the vault, summon a missing ball |
| Tap F7 | Recenter the camera while the clock keeps running |
| Hold F7 for at least one second, then release | Return to the map landing or escape to open ground |
| F8 | Travel between regions, return to Scrap Yard or resume the map for your size |
| Enter | Take the hat, open setup, finish Free Play or Scavenge early, or set up another round after dismissing the result |
| Esc → Quit | Quit from normal gameplay. Close any open result first |

Large balls take longer to turn. Brake before a sharp corner. If a menu interrupts your movement, release the keys and press them again when the round resumes.

The upper-left display shows diameter, time, pickup count, growth and the latest pickup. A cluster can score before every model attaches. Watch for brief notifications when the tutorial display is busy. Controls and prompts are in English. Pickup names use your game language where available. Scavenge checks an object's own name first, then a translated category or an English fallback.

## Modes

- **Free Play** has no time limit. Collect Boston to finish or press **Enter** to stop early.
- **Time Attack** lasts 180 seconds of active play. The F6 question, F8 menu and transfers pause the clock. Contacts accepted before zero count even if the models are waiting to attach. Boston scores once, then you can keep rolling. Only full rounds qualify for a session best at that starting diameter.
- **Scavenge** follows Free Play and also collects eligible loose items into your inventory. They stay with your character between rounds. Quest items, owned objects and blocked pickups are excluded. Scrap Yard and the miniature maps award course pickups only.

## From Boston Streets to Earth

Above **12 m**, the **MAP** ratio shows how much distance one course meter represents. At 1,000 m the display switches to kilometers. Transfers at 24 m, 650 m and 16 km happen automatically. Your size and score carry over.

| Diameter | Where to roll |
| --- | --- |
| 24 m | **Boston Streets**. Aim for the middle of a block or landmark. The streets stay in place |
| 650 m | **Greater Boston**. Follow the Charles to the harbor and lift whole sections of road, hillside and island |
| 16 km | **Earth**. Collect city centers and look for the gold ring on the northeast coast of the United States |
| 28.12 km | **BOSTON Ready**. Follow the directions on the display and roll over the city outline inside the ring. If you miss it, turn back |

Each lot scores once per round, even if its buildings change detail as you approach. A miniature of the lot can ride on your ball. Collected lots stay cleared through detours and return for the next round. See the [map scale guide](docs/SCALE.md) for the larger tiers and the Boston measurement.

## Travel with F2 and F8

**F8** opens the region menu. Visit the **Commonwealth** at Starlight Drive-In, **Far Harbor** or **Nuka-World** at Nuka-Town USA. Below 24 m you can also choose **Scrap Yard**. From 24 m, choose **Resume map** to rejoin the map for your size. If you reach 28.12 km on a detour, use this option to find Boston on Earth. **Keep rolling** closes the menu without moving.

**F2** handles local trips. Normal door activation and fast travel are disabled while rolling. Room limits range from 0.80 to 1.60 m. Nuka-Town Market accepts balls up to 1.60 m. At 9 m the HUD shows **Towns only**. At 650 m F2 entrances close, but exits and F8 travel stay available. Use **F8** on miniature maps.

The [travel guide](docs/LOCATIONS.md) lists every start, supported door and size limit. Custom builds can add [more regions](docs/REGIONS.md) to F8.

## View or escape

**Tap F7** if a wall pushes the camera into the ball. The view briefly switches to first person, then returns to third person. If you are still stuck, **hold F7 for at least one second and release it**.

- On a miniature map you return to its landing.
- Elsewhere, a ball of 9 m or more goes to Scrap Yard. Smaller balls and balls leaving the yard go to Starlight Drive-In. Hold and release F7 again near that landing to reach Scrap Yard.

Wait for the destination and HUD to appear before pressing another key. Tight rooms and uneven ground can still clip the camera or ball. A temporary perk and ghost protection reduce the risk of combat. Scripted encounters can still start, and enemies may attack if protection lapses.

## How collection works

Choose from 20 starting sizes and grow through 31 tiers. Here are a few things to aim for before you reach Boston Streets.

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
| 12.00 m | A walking machine |

The game checks the path the ball travels between updates. Size, shape and growth tier affect what you can collect. Long handles and trunks can lift the ball. At small sizes the center shifts to keep the ball within reach of the pilot's hands. Sharp turns can still leave a gap or cover the fingers.

The course can supply up to 16 loose targets at once. The shell holds up to 20 visible pieces, favoring large or long objects. Early pickups like pool balls shrink away as you grow through 32 to 46 cm. Older pieces can shrink to 66% and then 29% before disappearing. Your score stays intact. The ball changes surface patterns at 9 m, 55 m and 650 m. Transfers rebuild the visible pieces.

People, creatures and landmarks on the course are miniature props. Collecting a district leaves the corresponding Commonwealth location intact. In the Commonwealth, eight individual objects can temporarily disappear. From 1.48 m, try four speakers at Starlight and a drum each near Finch Farm and Greentop Nursery. From 3.50 m, try a tree at Sanctuary and another at Red Rocket. Each can score once per round. Transfers and cleanup request their return.

Of 244 built-in entries, 200 are loose junk candidates. The catalog maps 4,079 additional entries from 29,666 game and expansion records, with 2,701 distinct course model paths. Of those 4,079 entries, 599 qualify for Scavenge checks. The game checks each actual object before transferring it.

## Earlier scores and credits

In [earlier tests](docs/PLAYTEST.md), one Free Play run reached **29.20 km after 535 pickups**. Two Time Attack runs went from 18 cm to **1.69 m** and from 16 km to **36.48 km**. Those builds predate the three maps and keyboard steering. Some earlier tests stalled during a transfer or a second large-ball start.

Scrap Roll by Party1Noodle features four original instrumentals, *Rollout*, *Cap Parade*, *Harbor Hop* and *Orbit Soda*. The project used Sound for *Rollout* and OpenAI ImageGen for texture artwork. The original source code is available under [GPL-3.0-only](LICENSE.txt).

The two Boston maps use terrain, water and building placement data from Fallout 4. The original game models and textures they reference stay in your game archives. Earth uses public-domain geography from Natural Earth. The Boston outline uses municipal boundaries from MassGIS (Bureau of Geographic Information), Commonwealth of Massachusetts EOTSS. See the [map sources](docs/SCALE.md).

## Finish safely

**To finish a round**, press **Enter** in Free Play or Scavenge, or let Time Attack reach zero. The result stays up for a screenshot. The game never captures or uploads one. Dismiss the result and press **Enter** again to choose the next round. A replay on the open yard floor starts where you finished, facing the center.

**To return to the main menu**, press **F6** during a round. **No, keep playing** resumes with your score and time intact. **Yes, end round** opens the final result. An early Time Attack result shows elapsed time and size. Dismiss the result to return to the main menu. After a normal result, press **F6** and choose **Yes, main menu**. You can also choose **Main Menu** on the mode screen.

**To close the game**, quit from the main menu or choose **Esc → Quit** from normal gameplay. Avoid saving during a round. Wait for Fallout 4 to close completely before switching MO2 profiles.

Each session uses a fresh character. To play the Fallout 4 campaign, select a different profile with all Scrap Roll files disabled and start a new game there. Never move saves between the two profiles.
