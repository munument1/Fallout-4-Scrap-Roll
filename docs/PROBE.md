# Attachment test and next experiment

## Observed on 2026-12-31

At Starlight Drive In, `SRCProbe.EquipTest` explicitly gave the test character both items, equipped them and drew the melee weapon. Both entries showed as worn. The green cylindrical hat and orange controller were visible. The test did **not** exercise an equipment-change event.

`SRCProbe.Begin` tried two parent links, first `orb.AttachTo(pilot)` and then a pivot created by `pilot.PlaceAtNode("Root", …, true)` with a second ball on its first socket. The character exposed Root, COM and Pelvis. The character did not expose REF_ATTACH_NODE. The ball mesh did. Both approaches left their world positions behind. The free-camera views also showed the player leaving the balls. Having a loaded child, a populated handle or a true Ready flag did not establish follow.

| Sample | Player X, Y, Z | First ball X, Y, Z |
|---|---|---|
| Before walking | −41670.41, 58098.50, 3896.00 | −41559.72, 58067.83, 3958.00 |
| After the first walk | −41508.90, 57898.60, 3915.29 | −41559.72, 58067.83, 3958.00 |
| After the second walk | −41450.47, 57879.98, 3923.54 | −41559.72, 58067.83, 3958.00 |

The first horizontal displacement was **256.99 game units for the player and zero for the ball**. The [five samples](../test/collect/probe-motion.json) include the pin, pivot and second ball. Frame captures were kept local. The session ended with the original save and configuration hashes verified.

## Repeat manually

1. [Build the diagnostic](BUILD.md#3-rebuild-the-attachment-test). Use a separate test profile with its own INIs and saves, no existing character, and autosaves off. Stage the three files in `build/collect/Probe` together as one test mod. Never combine them with the old arcade build. Use matching F4SE and the official masters.
2. Open the console at the main menu and enter `coc StarlightDriveInExt` to create a disposable test character. Once loaded, switch to third person and find open ground. In the recorded test the initial placement was near (−41668, 58097, 3985). The player settled to ground level. Nearby enemies and cars can disrupt this test.
3. Run the commands below individually, closing the console after each quest function so Papyrus has time to finish. Call EquipTest and Begin just once per session.

```text
help "SRCCollector" 4 QUST
cqf SRCCollector "SRCProbe.EquipTest"
player.showinventory
cqf SRCCollector "SRCProbe.Begin"
sqv SRCCollector
```

4. Once `Ready = True`, read the actual runtime IDs from `sqv`. Record `player.getpos x`, `player.getpos y` and `player.getpos z`. Run the same three queries with the ball ID in place of `player`. Repeat for `pivot` and `twin`. Do not reuse IDs from a different launch.
5. Walk for about 0.75 seconds, record positions and inspect the scene. Turn, run `cqf SRCCollector "SRCProbe.Turn"`, close the console, then walk another 0.5 seconds. Compare the actual locations with the visible meshes. End the test without saving. Disable the diagnostic in this temporary profile.

The [session recipe](../test/collect/probe.py) and [adapter](../test/collect/isolated.py) are kept for developers who already have the separate local harness. Neither is required for the manual procedure or the build.

## Next engineering step

Keep this diagnostic as a baseline. Add a separate `SRCFollow.psc` implementation and test entry point. [shell.py](../collector/shell.py) reserves the name on a future activator. Keep locomotion and the camera in the engine. Move only the collision-free ball. Separate its movement loop from item queries. Try short interpolated moves with bounded prediction and measure the player, visible center, contact center and update intervals together.

Check starts, stops, strafing, reversing, rapid turns, first and third person, combat, stairs, interiors, loading, saving, reloading and a fast weapon swap. Stop pending motion before disposing of a reference. The next build is ready for item collection work when walking no longer leaves a stationary ball, direction changes stay readable and there are no stale visuals or pickups on unequip.

For context, even the [previous game's motion test](https://github.com/munument1/Fallout-4-Scrap-Roll/blob/156d15606514e7b238c83f1c89500acf1e93b10b/docs/HANDOFF.md#reproduce-the-movement-issue) delivered only 24 mover updates in 4.12 seconds at roughly 59 rendered frames per second. Those figures belong to a different implementation. No update-rate test has been run for a working Collector follower.
