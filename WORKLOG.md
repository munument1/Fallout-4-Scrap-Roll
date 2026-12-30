# Scrap Roll development log

## 2026-12-30

### Region extensions

- Added the F8 destination schema, a base-game example and a fictional plugin entry. Each page accommodates six destinations, up to 72 per build.
- Verified five offline tests covering names, file types, duplicate entries, local form IDs, numeric bounds and every supported page count.
- A valid entry still needs a live landing test. The generator cannot determine whether an add-on places its marker on safe ground.

### Commonwealth measurements

- Added read-only placement and terrain tools for a local installation. The placement cache contains 296,062 references on the current test build. Exterior measurements include orientation, scaled bounds, water and land height. Generated data stays outside this repository.
- Passed five synthetic tests in isolation and an optional sixth check against the local master. The test builds its own tiny world in a temporary directory.
- Rebuilt the two transport layers using measured bridge and road locations. Twelve serialized meshes passed an offline check for duplicate road faces and surfaces buried beneath the terrain at triangle centers. The city layer has 61,141 triangles and the regional layer has 71,756.
- Made detailed and distant variants for 22 landmarks, including the ballpark and the State House. Both variants passed winding checks. In-game visibility, collisions and collection are still being tested.

### Installed art and terrain

- Added building and material catalogs that check file names in a local installation. The public tools read the archive indexes and master records. They do not unpack mesh or texture payloads.
- Located 8,596 eligible base forms. Among those forms, 2,713 have validated distant models. The two downtown tower shells at Mass Fusion and Trinity have explicit models under the LOD directory. A building made of many parts can share a single distant model.
- Verified 3,060 terrain tile pairs at four resolutions and twelve families of surface textures. A tile's model-space normal cannot substitute for a tangent-space normal. Tile orientation is still subject to an in-game check.
- Checked oriented footprints for 3,427 city and 4,213 regional low-rise sections. Their purposes are to group pickups, select matching models and provide a fallback where the local model is incomplete.
- Passed six additional offline fixtures for signed coordinates, UV boundaries, clipping, and the four-slot filename layout. Run `python -I -B -S test/test_harbor_catalog.py` without a game installation.

### Harbor lots and distance detail

- Surveyed 3,274 building sections on Boston Streets and 4,061 on Greater Boston. The current maps contain 963 and 700 removable lots. A district model can cover many sections. At the regional scale, shoreline and roadway pieces can travel with a neighborhood.
- The two maps reference 13,469 installed placements. 9,160 have an explicitly matched near model and a different distant model. The LOD controller changes at most two groups per pass, keeps up to 32 near groups, and uses a wider departure radius.
- The new terrain builds use 203 path bindings, with registered, original art for additional soil, stone and vegetation materials. The two elevated roads are fitted separately at Mass Bay Medical Center.
- Verified 22,629 single and paired child placements in the generated yard. An isolated launch showed the ball collecting four lots, a group of active LOD parents and a normal result screen. Movement across the street was slower than expected in this trial. Lighting, stability of the camera and frame times still need work.

### Scale and surface detail

- Registered paving, asphalt, brick and foundation materials to the Commonwealth grid. Each surface keeps the same phase and physical size on both maps. A 64-unit paving slab measures 17.75 map units in Boston Streets and 6.50 in Greater Boston. A 539-unit car spans about 8.4 slabs on either map.
- Kept detailed landscape materials in the playable area and restricted distant terrain atlases to the outer scenery. Checked the twelve street texture mip chains and the written UV coordinates for all eight map and material combinations.
- Placed 7,088 installed model references in the street scene and 6,731 in the regional scene, grouped into 963 and 700 collectible lots. Of those placements, 9,159 have a matching lower-detail model. The builder reads the assets from the local installation.
- Switched lot contact tests to a spatial grid. Rolling now sweeps the space between two positions. A collected lot stays hidden at both detail levels. Movement on the raised camera support uses continuous translation.

### Dedicated profile and testing

- Added the Full build tools, source art, music, character controls, region routing, camera, scoring and offline checks. Use a separate Mod Organizer 2 profile with local saves.
- In separate 1024 × 576 trials before the latest surface pass, the street and regional courses collected 39 and 36 lots. The measured averages were 57.0 and 56.6 frames per second over short routes. Hardware, background activity and camera direction affect these measurements.
- A direct Earth trial passed the Boston threshold, collected the final target and returned to the main menu. An uninterrupted trip from the smaller maps through Earth still needs verification.

### Road contact and terrain shading

- Measured the exported car and nearby road panel at the same six native coordinates on both Boston maps. A 539-unit sedan measures 8.422 squares by its placement bounds and 8.384 squares by its silhouette. All 48 tire contacts are within 0.000001 local units of the supporting surface. The test also rules out overhead decks and open water.
- Joined short road ends with opposing tangents and aligned widths. The two Street reference photographs now aim at the new wheel heights. Copies of the floor and pickup retain the same surface data.
- Photographed 28 surface samples plus seven levels of vertex brightness on four materials in the installed game. The opaque response informed the ground shader. The soil and rock now meet along irregular edges. Both stages retain their original horizontal area and water coordinates.
- Replaced a trial with translucent overlays. The opaque ground uses 1,081 custom mesh draws for Boston Streets and 5,062 for Greater Boston across their entire model lists, down from 1,100 and 8,109 in the overlay experiment. These counts exclude installed building references and do not predict the frame rate.
- Verified the eight paving and map combinations, RGB and UV bytes across paired floors, the generated distance tables, and 11 offline checks of the compiled input and movement scripts. The tests include out-of-order key releases, a turn between motion updates, braking and delayed reports of the actor's position.
- Captured 59 in-game views including matched close-ups of all six sites. The parked car and striping kept their proportions in both scenes. The hill boundaries softened, though larger areas still showed repeated rock patterns. An uninterrupted run is still pending.

### Ridge texture and a continuous run from Boston Streets

- Added an ImageGen color, normal and specular set for wide outcrops. Natural rock and scrub use a pair of smooth UV shears to break up straight lines of repeats. The shallows darken where they meet deeper water. Paving measurements on the two maps still agree. All 48 sampled wheel gaps at the six comparison sites are below 0.000001 board units in magnitude.
- Reproduced a stalled accelerator in an earlier live trial. A late release could survive the end of a hold and consume every later press. Updated the input handler to expire unmatched releases and keep at most one possible out-of-order tap per key. Thirteen offline compiled input and movement checks passed.
- Completed a single Free Play session starting at 24 m in Boston Streets. The driver used steering keys and adjusted the camera between maps. All growth came from contacts. After three turns and two automatic map transfers the 165th pickup was Boston. The result showed 29.46 km and the game returned to the main menu. This run covered tiers 18 through 30.
- Checked 59 additional in-game views of the two Boston maps. A separate look at the rolling ball showed that small attached buildings can blend into the highly patterned surface. Improving their legibility is the next task.

### Building and terrain courses in three worlds

- Replaced direct entry to giant maps with seven starting sizes from 18 cm to 2.90 m. Keep the pilot small throughout the run. Use F8 to travel with the current score and independent progress for each world.
- Added the building and terrain courses for Far Harbor and Nuka-World. Use the game's named region boundaries and exterior subblocks to group terrain. Resolve measurements from a local installation during the build. The generated lot table now stays in the local build.
- Every building group has to score before its region opens. Boston has 963 lots and 160 regions, Far Harbor has 239 and 51, and Nuka-World has 267 and 34. Only the Commonwealth gates Earth. A direction and distance help find the last group.
- Kept the small core orange. At 9 m and above, choose among 41 measured covers with raised surface detail. Each includes 116 embedded pieces alongside the separate mounted pickups. Enabled shadow reception for the custom building atlas.
- In a compiled Papyrus regression with simulated engine calls, all 1,714 groups and 13 Earth targets scored once. Enter restored every group on replay. A physical game run is in progress. The earlier shortcut to 24 m mentioned above is no longer in the menu.

### Fractured coastlines and input recovery

- Gave the last two surface stages a torn cross section with deep ridges, strata and tapering roots. The fracture starts at 4,210 m. Earlier surface models retain their geometry.
- Reshaped the underside of 241 mounted land pieces across all three regions. Coastlines, interior holes, placement and pickup radii stay in place. Four standalone structures in the Commonwealth stay free of soil.
- Let the player equip the lift hat during a Vault announcement. Release held steering when switching areas or recovering from a stuck position. Time out a missing travel or exit dialog without applying a late reply.
- Added regression checks for closed meshes, stable shorelines and the input changes. The live test on the preceding revision reached 177 of 239 groups in Far Harbor before a travel prompt went missing.

### F8 dialog checks

- Updated the test runner to execute the compiled menu watchdog during clean builds. An unrecognized method in that runner interrupted the first source build after the input change.
- Verified 2, 7 and 72 destination configurations, including a missing prompt, a lost nested menu, cancellation, delayed answers and a normal retry. These are compiled-script tests with simulated engine calls.
- In a fresh Fallout 4 test as Nate, walked from the cryopod via the Pip-Boy, door controls and hat stand to the lift. Started Time Attack at 18 cm on the surface. The F6 question held the clock at 172 seconds. A second F6 ended the round with 12 items and a 29.61 cm ball. Confirming the result returned to the main menu. The separate test profile was closed and its settings restored.

### E at local entrances

- During a round, E checks the closest supported doorway and the landing used when you come back through it. Normal activation stays suppressed. E keeps its regular role in Vault 111 and its pre-round handling at the hat and the orange ball.
- A room that is too small shows its name and diameter limit. An unrelated open exit can no longer pull the player out of town. Press E at a town entrance or arrival point to leave. Inside a supported room, Scrap Yard, the Institute or Nuka-Town Market the exit works from anywhere, including after the ball has grown.
- Kept the broad route functions available for other scripts. Player input uses Contact and FollowContact. The second check rejects a stale selection after movement, a change to either door or growth. The former F2 binding has been removed.
- Verified the compiled scripts with simulated engine calls. All 13 door pairs supported 26 round trips from the door and its exterior landing. The checks rejected 52 oversize and 208 unavailable selections. Separate tests covered 42 town round trips, both Nuka-Town Market approaches, missing expansions, boundaries and F7 recovery. F8 was checked with 2, 7 and 72 destinations.
- Checked the event in two isolated Fallout 4 sessions. The driver placed a disposable character by each gate and used the regular E input. At 18 cm the trip went through Goodneighbor, The Third Rail and back to the street. At 2.90 m the same pub showed its 1.45 m limit without changing the field or score. Pressing E on a side street reported that there was no nearby door. Both sessions left via the town entrance and reached Starlight with their current diameter and pickup count. Both then used the F6 result and main menu path and verified that the original settings and saves were intact.
- The full-scale course still uses the mod's own models for people, radroaches and mole rats. Their display names can come from the installed game. This pass changed the key and door detection, including feedback when a doorway is too small.

### Residents, creatures and travel

- Replaced the five course actor figures with workshop props. Use Goodneighbor for residents. On full-size maps, live actors provide the name, race, bounds, scale and facing. The scanner combines nearby references with the installed actor lists. It checks the path of the ball between updates and ignores a discontinuity such as a teleport.
- An eligible spawned actor can attach directly. Placed characters and world transfers can use a temporary actor created from the resolved character base. The game checks the source's equipment, hides the source and retains the pickup across travel. The temporary visual can move to the next destination with the ball. Clothing, face details and idle animation can vary. The attachment records contact orientation. It does not snapshot individual bones.
- Small items settle into the shell as the ball grows. The 20 visible slots favor large or elongated objects. Travel retains the score, names and eligible mounted pieces. The F6 result and return to the main menu end the round.
- Indexed 10,391 authored actor placements in a local installation, including 1,155 persistent references. The builder produced 4,035 exterior lists across ten worlds and 386 interior lists. The median exterior list contained five actor bases. The index uses the starting positions in the masters. Separate searches cover moving and newly spawned actors.
- During development an isolated 2.90 m run through Goodneighbor collected Finn and two more residents among 11 pickups. A second run carried the same temporary actor through Far Harbor, Nuka-World and the Commonwealth. A creature trial used a mole rat and a radroach placed in Scrap Yard. Each test returned to the main menu and verified the original settings and saves. These tests cover a sample of actors and outfits.
- Separated outfit matching from the driving quest and moved the large Goodneighbor menu start into the street. Ordinary E travel still leads to the gate. Compiled-script checks covered 266 lookup cases, 35 size decisions, 16 contact cases, the landing threshold, attachment spacing, duplicate filtering, turning and travel. An outdoor turn now requests rotation at the same foot position. A separate safeguard pauses the round clock under a covered street view and requests a reveal only after the active cell and HUD are ready. Compiled tests checked both turn directions, the clock and guards for loads, scenes and modal prompts.
- On the latest build the Goodneighbor menu start framed the whole 2.90 m ball. The driver used four turns and four forward presses before the first inspection. Two residents registered and both mounted before the final results. No fade recovery was needed on this run. A wall can still push the camera close in tight spaces.

### Carry the ball's rotation through travel

- Kept the ball's orientation relative to the driver when a door or the F8 menu changes the direction of travel. The driver stops before steering is released. While the destination settles, a shove from the environment moves the center of the ball without turning the surface. The first driving input restores rolling.
- Moved the Far Harbor arrival farther onto the boardwalk. Compiled drive tests include a lateral displacement at the destination followed by steering or a deliberate roll.
- On the Steam runtime, a Wastelander rolled under the ball and went to Far Harbor, Nuka-World and back to the Commonwealth. All three arrivals retained the same pickup, slot and diameter of 2.945089 m. The largest measured change in the ball's tilt relative to the driver was below 0.00002 degrees. One temporary actor handled all three destinations. The test measured the orientation of the ball. Individual joints can still move. A passenger on the underside can be partly buried in the ground.

### Shorter start instructions

- The first-run notes now explain the Vault 111 shortcut, optional party hat and ball menu. Removed the extra Pip-Boy notification from the mod. The starting quest, doors and equipment are unchanged.
- Live checks on the preceding build confirmed two directly attached creatures, a clothed Wastelander picked up with forward motion and a pre-placed Goodneighbor Drifter. The direct pickups used the actors on the course. The resident used a temporary character based on the original. A wall can still obstruct the camera in town.

### Retry the orange ball at the surface elevator

- A Nora test reached Vault 111's exterior with the hat equipped and both departure stages complete. The elevator briefly took control back after Scrap Roll entered the surface phase. The ball never appeared during the 48-second check.
- The surface phase now permits another attempt until a ball is successfully placed. F6 remains available if the player needs a replacement. The new compiled-script test reproduces the failure in the preceding build. It covers a late scene, a failed placement and a successful retry, then checks that the timer leaves exactly one ball waiting for interaction.

### 2026-12-30 · Outdoor starts and existing street objects

**Here** is first in the location menu. It starts the round on the current game map. The optional Scrap Yard retains its practice targets. Below 92 cm in a regular exterior, the starter pool uses up to eight Fallout 4 miscellaneous items in the current size band. Each can fall or roll with the game's own physics. Only travel replenishes the pool. The helper retires distant extras, clears any remaining ground placements at the cutoff and stays off in interiors.

Free Play and Time Attack now borrow eligible loose objects already present in the world. A separate ledger tracks originals across trips and enables them again at round cleanup. Scavenge keeps its inventory transfer for eligible loose items. Starter extras never go through that transfer.

The Commonwealth street filter covers 2,671 movable placements and 491 vehicles. A list of 62 base IDs narrows each search. The generated script checks the exact placed ID and base ID together, so identical models at unreviewed addresses do not qualify. Native visibility, size, ownership and damage checks still apply. Movable objects stay out of inventory even in Scavenge. The street filter leaves precombined geometry intact. It does not affect the eight separate fixture contacts.

**Scope.** The placement counts describe the offline list. The live sessions used disposable characters and selected starting positions for filming. No test helper added items or residents during these runs.

- In an early capture at Starlight Drive-In, the 18 cm start placed eight starter items. A flip lighter grew the ball to 19.58 cm. The distance check retired five extras. The car in front blocked the last camera angle.
- On the expanded build, Goodneighbor started at 2.90 m with zero starter items. The first two contacts raised the diameter to 2.99 m. The same resident was still mounted after another 8.4 m of travel. Two more residents touched the ball before F6. The result showed four different actor references and 3.07 m. The game used same-base copies for these four appearances and returned to the main menu.
- The compiled-script checks exercised all listed ID pairs and all 62 base models against the local Atlas. Negative cases cover a different world, a wrong base, a changed load-order prefix, destruction and vehicle damage. Those checks simulated engine calls. They do not prove every listed object is physically reachable.

### 2026-12-31 · Contacts on the road

- Each object search follows the recent turns of the ball. Ground items can leave the pilot's view before a search finishes. An outdoor pickup can still count if the ball passed over it and the walking line also crossed it at ground level. The search checks ownership, quest flags, size, the current world and the exact placement of screened street objects. A long jump between samples does not connect two distant points.
- The controls now pair a burst of early key releases with late W or S presses. The input check reproduced that ordering with both pedals. One earlier location shoot ran past the tire stack after a short throttle input. The new Red Rocket run stopped 4.89 m after the start. This single run does not establish worst-case latency.
- Unnamed tires, crates, bins and file boxes now have fallback labels in 12 languages. The game still gets the first chance to supply the actual item name.
- At Red Rocket, a 1.48 m ball collected the three existing tires by the sign. Two registered from the recent path. The HUD read Tire, 3 items and 1.51 m. All three references were enabled after cleanup. Physics moved them 5 to 87 cm from their starting points.
- On the prior input build, an 18 cm start at Starlight scattered eight pieces. An ashtray attached, the diameter reached 19.58 cm and one replacement appeared. Cleanup cleared the remaining pieces. A later console transfer to a third location in the same filming session stalled. The driver cancelled that transfer, quit normally and verified that the personal saves and profile settings were unchanged.
- Compiled-script checks covered the search window, turns, height, ownership, early releases and 4,079 item names. The placement and item-name sweeps use simulated engine calls. No camera driver, game files or captured media are included here.
- A second run on the same stack scored three tires. F8 took the ball to Far Harbor and then Nuka-World with all three models and a diameter of 1.507658 m. The clock paused for both transfers. During one transfer the game took about two minutes to answer the next input query. The Fallout 4 loading screen was visible for part of the trip. F6 returned to the main menu.

### 2026-12-31 · One plugin and two archives

- Full installs one regular `ScrapRoll.esp` with 49,659 new records. Its only masters are the base game and the six original expansions. Keep both BA2 files beside it. Remove loose files from earlier development builds before starting a new game in a dedicated profile.
- The build links the seven intermediate modules, remaps references and CELL groups, and checks every linked record against the input. Runtime lookups for travel, the cap, the detection perk, map geometry and pickup lists use the combined file. The region builder now generates entry points for that file.
- The archive check decoded 3,057 general assets and 141 textures and compared their bytes with the staging files. Audio stays uncompressed in the general archive for streaming. The textures archive carries the mip chains.
- The compiled scripts completed the 1,714 building and terrain groups with simulated movement. The on-location captures and the earlier tire and travel observations predate the merge. This release check did not launch Fallout 4 with the final ESP and BA2s.

### 2026-12-31 · A faster soundtrack

- Replaced all four instrumentals with new performances made with OpenAI Sound. Rollout starts with a drum fill and short brass phrases. Cap Parade alternates horns and percussion. Harbor Hop uses surf guitar and organ. Orbit Soda pairs a bright synthesizer theme with fast breakbeats.
- The four tracks keep their original playback slots of 64, 80, 84 and 96 seconds. Each game file is stereo PCM16 at 48 kHz. The release retains the same ESP and texture archive. Only the main BA2 changes.

### 2026-12-31 · Mouse controls, interaction prompts and new starting locations

The [handoff notes](docs/HANDOFF.md) separate the in-game mouse and HUD checkpoint from the unfinished four-start changes. The new menu uses Here, Diamond City, Goodneighbor and The Castle. The previous test still showed ball lag. The map build, active HUD and movement need further work before release.
