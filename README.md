# Scrap Roll

Grow a ball from an 18 cm handful of junk into a skyline. Scrap Roll is an original arcade mod for Fallout 4 on PC. It runs in a dedicated Mod Organizer 2 profile. Each session begins with a new character in Vault 111. Keep campaign saves in a different profile.

**Development snapshot** · The extension tools below can be used now. Gameplay, maps and packaging are under active testing. This checkout does not yet contain the complete game build.

## Add a destination

[Region guide](docs/REGIONS.md) · [Example definitions](travel/regions.example.json) · [Development log](WORKLOG.md)

The region builder validates plugin-local IDs and emits matching menu pages and Papyrus routes. To run the five offline tests, use Python 3.14 in this directory.

```sh
python -I -B -S test/test_regions.py
```

## Check the map tooling

Run `python -I -B -S test/test_harbor_survey.py` from this directory. These five tests work without an installed game. To try your own measurements, set `FALLOUT4_DATA` to the directory that contains your copy of `Fallout4.esm`, then run `python tools/commonwealth_survey.py`. The optional `--local` test reads the local cache. Keep all generated measurements in the ignored build directory.

## Licensing

The original code is available under [GPL-3.0-only](LICENSE.txt). Game files, third-party mods, saves and test installations are excluded. This is an independent fan project.
