"""Compile registered 8 by 4 city atlases and repeating ground materials."""
from kit import DATA, QA, ROOT, MOD, put, save, sha, bgsm, maps, dds, seamless
from PIL import Image
import json
import sys

ART = ROOT / 'art' / 'harbor'
OUTPUT = ROOT / 'build' / 'harbor'
SHEETS = {
    "Masonry": ("Brick", "Stone", "Factory", "Tan"),
    "Tower": ("Red", "Patina", "Fluted", "Glass"),
    "Coast": ("Water", "Sand", "Scrub", "Rock"),
    "Paving": ("Dirt", "Paving", "Asphalt", "Concrete"),
    "Industry": ("Rust", "Wood", "Steel", "White"),
    "Wharf": ("Shoal", "Gold", "Green", "Roof"),
}
EXTRA = {"Enamel": ("Amber","Port","Mint","Vermilion"),
         "Vacant": ("Ruin","Smoked","Mill","Slate")}
TILES = {name: (2*(n%3)+i%2, 2*(n//3)+i//2)
         for n, row in enumerate(SHEETS.values()) for i, name in enumerate(row)}
TILES.update({name: (6+i%2,2*n+i//2) for n,row in enumerate(EXTRA.values()) for i,name in enumerate(row)})
REPEAT = ("Sand", "Scrub", "Rock", "Dirt", "Paving", "Asphalt",
          "Concrete", "Rust", "Wood", "Steel", "White")


def color_atlas(size=256, extra=False):
    """Pack the 24 original tiles in the layout used by both companion maps."""
    atlas = Image.new("RGB", (6*size, 4*size))
    if extra:
        atlas = Image.new("RGB", (2*size, 4*size))
    for sheet, keys in (EXTRA if extra else SHEETS).items():
        with Image.open(ART / (sheet+'.png')) as source:
            assert source.width == source.height
            half = source.width // 2
            for i, key in enumerate(keys):
                x, y = half*(i%2), half*(i//2)
                px, py = TILES[key]
                if extra:
                    px -= 6
                tile = source.crop((x+8, y+8, x+half-8, y+half-8)).convert("RGB")
                atlas.paste(tile.resize((size, size), Image.Resampling.LANCZOS), (size*px, size*py))
    return atlas


def layout():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    color_atlas().save(OUTPUT/'Color.png')
    color_atlas(384,True).save(OUTPUT/'Facades.png')
    save(OUTPUT/'layout.json', TILES)


REGIONS = {"Upland": ("Ridge", "Pines", "Cinder", "Salt"),
           "Lowland": ("Basin", "Weeds", "Waste", "Flood")}


def add_regions(report):
    from materials import verify_dds, material_files
    from contextlib import ExitStack
    dims = (512, 512)
    with ExitStack() as stack:
        images = {}
        for name in (*REGIONS, "TerrainNormal", "TerrainSpecular"):
            src = ART/(name+".png")
            im = stack.enter_context(Image.open(src))
            images[name] = im.convert("RGB")
            report["sources"][src.relative_to(ROOT).as_posix()] = {
                "sha256":sha(src), "size":list(im.size), "trace":"art/harbor/prompts.json"}
        for row, (name, tiles) in enumerate(REGIONS.items()):
            for j, tile in enumerate(tiles):
                k = "Harbor" + tile
                slot = report["materials"][k] = {"maps":{}, "crop":[j%2, j//2+row*2]}
                for i, key in enumerate((name, "TerrainNormal", "TerrainSpecular")):
                    im = images[key]
                    w, h = im.width/2, im.height/(4 if i else 2)
                    assert abs(w-h)<1
                    x, y = j%2, j//2 + (row*2 if i else 0)
                    crop = (round((x+.027)*w), round((y+.027)*h),
                            round((x+.973)*w), round((y+.973)*h))
                    texture = seamless(im.crop(crop).resize(dims, Image.Resampling.LANCZOS))
                    path = maps(k)[i]
                    fmt = 83 if i else 71
                    file = put(DATA/'Textures'/path, dds(texture, fmt))
                    slot['maps']['dns'[i]] = {"source":(ART/(key+'.png')).relative_to(ROOT).as_posix(),
                        "file":path,"window":crop, **verify_dds(file, dims, fmt)}
                slot['bgsm'] = sha(put(DATA/'Materials'/MOD/(k+'.bgsm'), bgsm(k)))
                assert material_files(k)==maps(k)
                print(f'{k:<18}  512 x  512 | D/N/S OK', flush=True)


def add_estuary(report):
    """Register the two sea materials separately from the small prop atlas."""
    from materials import verify_dds, material_files
    dims=(1024,1024)
    for i,channel in enumerate("dns"):
        src=ART/("Estuary"+("","Normal","Specular")[i]+".png")
        rel=src.relative_to(ROOT).as_posix()
        with Image.open(src) as im:
            assert im.width==2*im.height
            report["sources"][rel]={"sha256":sha(src),"size":list(im.size),
                                     "trace":"art/harbor/prompts.json"}
            for j,k in enumerate(("HarborWater","HarborShoal")):
                slot=report["materials"].setdefault(k,{"maps":{}})
                slot["crop"]=[j,0]
                n=im.height
                window=(j*n+14,14,(j+1)*n-14,n-14)
                texture=seamless(im.crop(window).convert("RGB").resize(dims,Image.Resampling.LANCZOS))
                path=maps(k)[i]
                fmt=71 if i==0 else 83
                file=put(DATA/"Textures"/path,dds(texture,fmt))
                slot["maps"][channel]={"source":rel,"file":path,"window":window,
                                        **verify_dds(file,dims,fmt)}
                if i==2:
                    slot["bgsm"]=sha(put(DATA/"Materials"/MOD/(k+".bgsm"),bgsm(k)))
                    assert material_files(k)==maps(k)
                    print(f'{k:<18} 1024 x 1024 | D/N/S OK',flush=True)


STREETBED = ("TarSeal", "Flagstone", "Herringbone", "Footing")


def add_streetbed(report):
    """Pack the three registered ground scans without resynthesizing either response."""
    from materials import verify_dds, material_files
    dims = (512,512)
    extent = None
    for i, (channel, suffix) in enumerate(zip("dns", ("", "Normal", "Specular"))):
        src = ART/("Streetbed"+suffix+".png")
        rel = src.relative_to(ROOT).as_posix()
        with Image.open(src) as im:
            assert im.width == im.height and im.width >= 1024
            if extent is None:
                extent = im.size
            assert im.size == extent, "Ground response must share color registration"
            report["sources"][rel] = {"sha256":sha(src),"size":list(im.size),
                                      "trace":"art/harbor/prompts.json"}
            edge = im.width//2
            for n, tile in enumerate(STREETBED):
                k = "Harbor"+tile
                x, y = n%2, n//2
                # Keep the old slab joints. Cut a narrow inset only to avoid
                # picking up a neighboring quadrant in the first mip levels.
                crop = (x*edge+6, y*edge+6, (x+1)*edge-6, (y+1)*edge-6)
                source = im.crop(crop).convert("RGB").resize(dims,Image.Resampling.LANCZOS)
                slot = report["materials"].setdefault(k,{"maps":{}, "crop":[x,y]})
                path = maps(k)[i]
                fmt = 83 if i else 71
                file = put(DATA/"Textures"/path, dds(seamless(source),fmt))
                slot["maps"][channel] = {"source":rel,"file":path,"window":crop,
                                         **verify_dds(file,dims,fmt)}
                if i == 2:
                    slot["bgsm"] = sha(put(DATA/"Materials"/MOD/(k+".bgsm"),bgsm(k)))
                    assert material_files(k) == maps(k)
                    print(f'{k:<18}  512 x  512 | D/N/S OK',flush=True)


def add_outcrop(report):
    """Supply a complete 6,144-unit rocky slope with one registered map set."""
    from materials import verify_dds, material_files
    k = "HarborOutcrop"
    dims = (1024,1024)
    entry = report["materials"][k] = {"maps":{}}
    extent = None
    for i,suffix in enumerate(("", "Normal","Specular")):
        src = ART/("Outcrop"+suffix+".png")
        rel = src.relative_to(ROOT).as_posix()
        with Image.open(src) as im:
            extent = extent or im.size
            assert im.size==extent and im.width==im.height and im.width>=1024
            report["sources"][rel] = {"sha256":sha(src),"size":list(im.size),
                                      "trace":"art/harbor/prompts.json"}
            fmt = 71 if i==0 else 83
            tex = seamless(im.convert("RGB").resize(dims,Image.Resampling.LANCZOS))
            path = maps(k)[i]
            file = put(DATA/"Textures"/path,dds(tex,fmt))
            entry["maps"]["dns"[i]] = {"source":rel,"file":path,"window":[0,0,*im.size],
                                       **verify_dds(file,dims,fmt)}
    entry["bgsm"] = sha(put(DATA/"Materials"/MOD/(k+".bgsm"),bgsm(k)))
    assert material_files(k)==maps(k)
    print(f'{k:<18} 1024 x 1024 | D/N/S OK',flush=True)


def add(report):
    add_outcrop(report)
    add_streetbed(report)
    add_regions(report)
    add_estuary(report)
    from materials import verify_dds, material_files
    sources = {}
    for sheet in [*SHEETS, *EXTRA, "Normal", "Specular", "FacadesNormal", "FacadesSpecular"]:
        src = ART/(sheet+".png")
        with Image.open(src) as image:
            rel = src.relative_to(ROOT).as_posix()
            sources[sheet] = rel
            report["sources"][rel] = {"sha256":sha(src), "size":list(image.size),
                                      "trace":"art/harbor/prompts.json"}
    for i, channel in enumerate('dns'):
        sheet = ("Color", "Normal", "Specular")[i]
        if not i:
            atlas = color_atlas(512)
            extra = color_atlas(512,True)
            reference = sources["Masonry"]
        else:
            atlas = Image.open(ART/(sheet+'.png')).convert('RGB')
            assert abs(atlas.width / atlas.height - 1.5) < .03
            extra = Image.open(ART/("Facades"+sheet+".png")).convert("RGB")
            assert abs(extra.width / extra.height - .5) < .03
            reference = sources[sheet]
        for tile in ("Town", *REPEAT):
            k = "Harbor" + tile
            if tile == "Town":
                dims = (4096,2048)
                crop = "8 x 4 atlas"
                texture = Image.new("RGB",dims)
                texture.paste(atlas.resize((dims[0]*3//4,dims[1]), Image.Resampling.LANCZOS),(0,0))
                texture.paste(extra.resize((dims[0]//4,dims[1]), Image.Resampling.LANCZOS),(dims[0]*3//4,0))
            else:
                dims = (512, 512)
                x, y = TILES[tile]
                w, h = atlas.width/6, atlas.height/4
                crop = (round((x+.024)*w), round((y+.024)*h),
                        round((x+.976)*w), round((y+.976)*h))
                texture = seamless(atlas.crop(crop).resize(dims, Image.Resampling.LANCZOS))
                if not i:
                    reference = next(sources[s] for s, keys in SHEETS.items() if tile in keys)
            slot = report['materials'].setdefault(k, {"maps":{}})
            slot['crop'] = TILES.get(tile,"8 x 4 atlas")
            if tile=="Town":
                slot["sources"] = list(sources.values())
            fmt = 71 if not i else 83
            path = maps(k)[i]
            file = put(DATA/'Textures'/path, dds(texture, fmt))
            slot["maps"][channel] = {"source":reference, "file":path, "window":crop,
                                     **verify_dds(file, dims, fmt)}
            if i == 2:
                slot['bgsm'] = sha(put(DATA/'Materials'/MOD/(k+'.bgsm'), bgsm(k)))
                assert material_files(k)==maps(k)
                print(f'{k:<18} {dims[0]:4d} x {dims[1]:4d} | D/N/S OK', flush=True)


def native_paths(catalog):
    """A closed set of allowed bindings. Only the installed color of an atlas
    can be used with a tangent-space shader. Its model-space normals cannot.
    """
    from harbor_skin import _lod_key
    result = {"GameLand"+name.title():tuple(paths) for name,paths in catalog.tiles.items()}
    for anchor, paths in catalog.lod.items():
        if anchor[0] not in (4,8) or not paths[0]:
            continue
        for k in ("HarborPaving","HarborRock","HarborDirt"):
            result[_lod_key(anchor,k)] = (paths[0],*maps(k)[1:])
    return result


def register_native(bindings, catalog):
    from kit import RUNTIME_TEXTURES
    from materials import material_files
    valid=native_paths(catalog)
    report=json.loads((QA/'materials.json').read_text(encoding='utf-8'))
    report['origin']='Original ImageGen surfaces plus installed terrain references. No installed texture data is packaged.'
    entries=report["materials"]
    for key in list(entries):
        if key.startswith("GameLand"):
            del entries[key]
    RUNTIME_TEXTURES.clear()
    for key,pair in sorted(bindings.items()):
        assert tuple(pair)==valid[key], (key,pair)
        RUNTIME_TEXTURES[key]=pair
        row=entries[key]={"maps":{},"runtime":True}
        for tag,path in zip('dns',pair):
            if path.startswith(MOD+'/'):
                ref=path.split('/')[-1].split('_')[0]
                row["maps"][tag]=entries[ref]["maps"][tag]
                assert row["maps"][tag]["file"]==path
            else:
                row["maps"][tag]=dict(file=path,installed=True)
        row["bgsm"]=sha(put(DATA/'Materials'/MOD/(key+'.bgsm'),bgsm(key)))
        assert tuple(material_files(key))==pair
    save(QA/'materials.json',report)
    folder=DATA/'Materials'/MOD
    for f in folder.glob('GameLand*.bgsm'):
        if f.stem not in entries:
            assert f.is_file() and f.resolve().parent==folder.resolve() and not f.is_symlink()
            f.unlink()


if __name__ == '__main__':
    if '--layout' in sys.argv:
        layout()
    else:
        report = json.loads((QA/'materials.json').read_text('utf-8'))
        add(report)
        save(QA/'materials.json',report)
