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

### Work in progress

- Replacing the first pass of the city and regional boards. The new models use the installed Commonwealth worldspace for placement measurements. Structural footprints and roof heights are checked separately from map markers.
- Testing a fixed-size pilot, independent steering and a third-person view. The first keyboard test confirmed that mouse orbit could leave the heading unchanged. Acceleration and input timing still need work.
- The original regional prototype reached its 16 km threshold in a live run. The transfer to Earth needs a successful repeat before release.
