# Scrap Roll development log

## 2026-12-30

### Region extensions

- Added the F8 destination schema, a base-game example and a fictional plugin entry. Each page accommodates six destinations, up to 72 per build.
- Verified five offline tests covering names, file types, duplicate entries, local form IDs, numeric bounds and every supported page count.
- A valid entry still needs a live landing test. The generator cannot determine whether an add-on places its marker on safe ground.

### Work in progress

- Replacing the first pass of the city and regional boards. The new models use the installed Commonwealth worldspace for placement measurements. Structural footprints and roof heights are checked separately from map markers.
- Testing a fixed-size pilot, independent steering and a third-person view. The first keyboard test confirmed that mouse orbit could leave the heading unchanged. Acceleration and input timing still need work.
- The original regional prototype reached its 16 km threshold in a live run. The transfer to Earth needs a successful repeat before release.
