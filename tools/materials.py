"""Package the retained ImageGen D/N/S triples for Scrap Roll using no synthetic details."""
from kit import *
import os

SOURCES={
    "shell/scales": ["Roofline", "CityBlocks", "HarborFront", "Coastline"],
    "roll": ["Orange", "Ivory", "Visor", "Flare"],
    "gym": ["Enamel", None, "Tread", "Steel"],
    "../american-roads/src/art/new_site": ["Gold", "Asphalt", "Concrete", None],
    "green":["Green"], "junk":["Salvage"], "yard":["Furniture","Rose"], "block":["District"],
}

def verify_dds(path, dims, fmt):
    b=path.read_bytes()
    assert b[:4]==b'DDS ' and b[84:88]==b'DX10'
    h,w,n=struct.unpack_from('<II8xI',b,12)
    assert (w,h)==dims and n==max(w,h).bit_length()
    assert struct.unpack_from('<I',b,128)[0]==fmt
    expected=148+sum(max(1,(w>>i)//4)*max(1,(h>>i)//4)*(8 if fmt==71 else 16) for i in range(n))
    assert len(b)==expected,(path,len(b),expected)
    with Image.open(path) as im:
        im.load()
        assert im.size==dims
    return {"sha256":sha(b),"format":"BC1" if fmt==71 else "BC5","size":[w,h],"mips":n,"bytes":len(b)}

def material_files(k):
    b=(DATA/'Materials'/MOD/(k+'.bgsm')).read_bytes()
    assert b[:4]==b'BGSM' and struct.unpack_from('<II',b,4)==(2,3)
    pos=63
    names=[]
    for _ in range(9):
        n=struct.unpack_from('<I',b,pos)[0]
        pos+=4
        names.append(b[pos:pos+n].rstrip(b'\0').decode())
        pos+=n
    assert names==maps(k)+['']*6
    assert len(b)-pos==128
    return names[:3]

def add_bark(report):
    """Original dry bark. Preserve Tulou's two ImageGen source images and paired prompts."""
    signature={'d':'11c4dd3cea2c8699858ba5934f8a7f5dd69f1e23e6d6164ba9df2fec8f7e821f',
               'n':'80a9fe058b2cd140c71310a8b42ef6cf5138487259c75b34c2fe65b13800917c',
               's':'3bfeae8e43acd6e6cc17f6bfab68a43943b1bea3441ac9ac8174b80289f841e2'}
    slot={'crop':'full square','maps':{}}
    report['materials']['Bark']=slot
    for i,s in enumerate("dns"):
        rel=('art/' if s=='s' else '../tulou/src/art/')+'bark_'+s+'.png'
        src=ROOT/rel
        shared=ROOT/'art/shared'/src.name
        if s!='s' and shared.is_file():
            src=shared
            rel=src.relative_to(ROOT).as_posix()
        assert sha(src)==signature[s],rel
        with Image.open(src) as image:
            assert image.width==image.height
            dims=(1024,1024)
            im=seamless(image.convert('RGB').resize(dims,Image.Resampling.LANCZOS))
            report['sources'][rel]={'sha256':sha(src),'size':list(image.size),'trace':'art/PROVENANCE.md' if s=='s' else (rel[:-4]+'.txt' if 'art/shared' in rel else '../tulou/src/art/bark.log')}
        fmt=71 if i==0 else 83
        path=maps('Bark')[i]
        f=put(DATA/'Textures'/path,dds(im,fmt))
        slot['maps'][s]={'source':rel,'file':path,**verify_dds(f,dims,fmt)}
    slot['bgsm']=sha(put(DATA/'Materials'/MOD/'Bark.bgsm',bgsm('Bark')))
    assert material_files('Bark')==maps('Bark')
    print('Bark         1024 x 1024  | D/N/S OK',flush=True)

def build():
    report={"origin":"GPT ImageGen source images. Separate color, normal and specular inputs for each surface.",
            "processing":"Matched crops across all channels. Lanczos resampling, 15 px edge blend, mips and BC packing. No height synthesis or generated albedo detail.",
            "sources":{},"materials":{}}
    for stem,names in SOURCES.items():
        for index,s in enumerate("dns"):
            src=(ROOT if stem.startswith("../") else ROOT/'art')/(stem+'_'+s+'.png')
            if stem.startswith("../") and (ROOT/'art/shared'/src.name).is_file():
                src=ROOT/'art/shared'/src.name
            rel=os.path.relpath(src,ROOT).replace('\\','/')
            if stem.startswith("../"):
                prompt=json.loads(src.with_name('prompts.json').read_text(encoding='utf8'))[s]
                assert prompt['tool'].endswith('GPT ImageGen') and sha(src)==prompt['sha256']
            with Image.open(src) as file:
                original=file.convert('RGB')
            w,h=original.size
            report['sources'][rel]={"sha256":sha(src),"size":[w,h]}
            for i,k in enumerate(names):
                if k is None:continue
                whole=stem in ("green","junk","yard","block")
                if k=="Rose":
                    # Isolate a salmon enamel detail so a tiny nose never loads a 2K shell set.
                    crop=(30,135,42,147)
                    dims=(32,32)
                elif whole and k=="Green":
                    assert w==h
                    crop=(0,0,w,h)
                    dims=(1024,1024)
                elif whole:
                    assert w==h*2
                    crop=(0,0,w,h)
                    dims=(2048,1024)
                else:
                    assert w==h
                    x=(i%2)*w//2
                    y=(i//2)*h//2
                    margin=0 if stem=="shell/scales" else 7
                    crop=(x+margin,y+margin,x+w//2-margin,y+h//2-margin)
                    dims=(1024,1024) if stem=="shell/scales" else (512,512)
                slot=report['materials'].setdefault(k,{"crop":crop,"maps":{}})
                im=seamless(original.crop(crop).resize(dims,Image.Resampling.LANCZOS))
                fmt=71 if index==0 else 83
                f=put(DATA/'Textures'/maps(k)[index],dds(im,fmt))
                slot['maps'][s]={"source":rel,"file":maps(k)[index],**verify_dds(f,dims,fmt)}
                if index==2:
                    f=put(DATA/'Materials'/MOD/(k+'.bgsm'),bgsm(k))
                    slot["bgsm"]=sha(f)
                    for tex in material_files(k):
                        assert (DATA/'Textures'/tex).is_file()
                    print(f'{k:<12}  {dims[0]:4d} x {dims[1]:4d}  | D/N/S OK',flush=True)
    add_bark(report)
    import harbor_materials
    harbor_materials.add(report)
    save(QA/'materials.json',report)
if __name__=="__main__":
    build()
