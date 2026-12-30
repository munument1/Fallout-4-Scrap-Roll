"""Filter base records and conservative placed-item hazards for the opt-in lists."""
from __future__ import annotations
import re
import struct
from collections import Counter
from dataclasses import replace
from pathlib import Path
from .catalog import CatalogError, GROUPS, JUNK, ITEMS, SCENERY, U, entries, walk, _text

# Only metadata from referenced game files enters the sidecar. BA2 contents stay local.
class MeshIndex:
    def __init__(self,roots,source_files):
        self.roots=tuple(roots)
        self.archives=[]
        stems={'fallout4'}|{Path(name).stem.casefold() for s in source_files for name in (*s.masters,s.name)}
        available={}
        for folder in roots:
            for p in folder.iterdir():
                if p.suffix.lower()=='.ba2' and p.stem.split(' - ',1)[0].casefold() in stems:
                    available[p.name.casefold()]=p
        self.paths=set()
        for file in available.values():
            with file.open('rb') as f:
                header=f.read(24)
                if len(header)<24:
                    raise CatalogError(f'Truncated archive {file.name}')
                magic,_,kind,count,offset=struct.unpack('<4sI4sIQ',header)
                if magic!=b'BTDX' or kind!=b'GNRL':
                    continue
                if not 24<=offset<=file.stat().st_size or count>file.stat().st_size//2:
                    raise CatalogError(f'Invalid filename table in {file.name}')
                f.seek(offset)
                for _ in range(count):
                    raw=f.read(2)
                    if len(raw)!=2:
                        raise CatalogError(f'Truncated filename table in {file.name}')
                    size=int.from_bytes(raw,'little')
                    value=f.read(size)
                    if len(value)!=size:
                        raise CatalogError(f'Truncated filename in {file.name}')
                    if value.lower().endswith(b'.nif'):
                        self.paths.add(_text(value).replace('/','\\').casefold())
                self.archives.append(file.name)
        self.loose={}
        for root in roots:
            mesh_dir=next((p for p in root.iterdir() if p.name.casefold()=='meshes' and p.is_dir()),None)
            if mesh_dir:
                for p in mesh_dir.rglob('*'):
                    if p.suffix.casefold()=='.nif' and p.is_file():
                        self.loose[str(p.relative_to(root)).replace('/','\\').casefold()]=p.stat().st_size>0

    def contains(self,path):
        k='meshes\\'+path.casefold()
        return self.loose.get(k,k in self.paths)

BAD_NAME=re.compile(
    r'quest|unique|legendary|script.?only|non.?playable|unplayable|test(item|object|weapon|armor)|^test|'
    r'password|accesscard|accesskey|keycard|securitycard|codebook|holotape(game|password)|'
    r'power.?armou?r|armou?r.?power|(?:^|_)PA_|powerframe|fusioncore|shipment_|debug|'
    r'(^|_)(?:mq|ms|bo?s|rr|dn|ff|inst|min|rad|vlt|npc|poi|dlc\d+mq)\d{2,}|'
    r'stage\d|workshop(?:trap|firework|artillery)|dummy|invisible|placeholder|(^|_)fake|suicide|trapweapon|explosive.?trap|'
    r'(?:test|_?copy\d+)$|(?:^|_)test|_test|unused|do.?not.?use|[\\/]powerarmor[\\/]|'
    r'(?:mq|ms|rrm|bosm|bosr|bosp|dn|acadiam|atomm|adv|vlt|^v|_v)\d{2,}|'
    r'(^|_)(?:ff|poi|dn|rrm|bos[mr]|oldms)|distresspulser|holotag|fusionpulsecharge|'
    r'swanfragment|schematic|playerhouse_|landgrant|synthcomponent|chipboard_chip|'
    r'mininu[kc]epart|V118_|fatmanbomb|mirelurkspawn|stealthboyquest|^skin|archetype|'
    r'preston|maccready|valentine|piper(?!ifle)|kellogg|cait|teagan|quinlan|tinkerheadgear|desdemona|'
    r'captainkells|hancock|sturges|clothesfather|lorenzo|gr[oO]gnakcostume|clothesmayor|shaun',re.I)
BAD_KEYWORD=re.compile(r'questitem|nodrop|nopickup|power.?armou?r|unscrappable|playercannotequip|nonplayable|^ObjectTypeKey$',re.I)
BAD_SCENE=re.compile(
    r'marker|trigger|(?:^|_)lod\d*|collision|invisible|dummy|navcut|occlusion|^fx|^vfx|skybox|'
    r'waterplane|lightshaft|^null|^test|^debug|^precombined|^roomportal|^visblock',re.I)
BAD_PATH=re.compile(r'(^|\\)(?:precombined|lod|markers|interface|terrain|effects|sky|camera)\\|(?:dummy|invisible|_lod\d*)[^\\]*\.nif$',re.I)
DIRECT_OBJECT=re.compile(b'\0\0\xff\xff(.{4})',re.DOTALL)
ALIAS_FIELDS={b'ALCO',b'ALFR',b'ALUA',b'ALFA',b'ALPC'}
LINK_FIELDS={b'XLKR',b'XESP',b'XAPR',b'XATR',b'XLYR',b'XLRT',b'XOWN',b'XTEL',b'XACT',b'XLOC',b'VMAD',b'XLCN',b'XLRL',b'XEMI'}
EXTRA_PLACEMENT_FIELDS={b'NAME',b'DATA',b'XSCL',b'XLYR',b'XLCM',b'XTRI',b'XPRD',b'XMSP'}
DISPLAY_RISKS={'scripted_reference','linked_or_owned_reference','special_reference','incoming_link'}
DISPLAY_STORY=re.compile(r'mqprewar|(?:test|unused|marker|trigger|debug|placeholder)|(?:V81|NukaNuke)$|'
                          r'flightdatarecorder|paintcanblood|dlc04paintcanred',re.I)

# Only familiar, ordinary vanilla guns with a matching, complete static model.
# The object carrying the localized label remains a WEAP. The model is inert.
# Reject replacements from later plugins, direct alias targets and mismatched paths.
WEAPON_MODELS={
    0x004822:('10mm',0x214013,'LS10mm',r'Weapons\10mmPistol\10mmLoad.nif'),
    0x0CE97D:('44',0x214004,'LSPistols',r'Weapons\44\44Load.nif'),
    0x00463F:('AssaultRifle',0x247F6F,'LSAssaultRifle',r'Weapons\MachineGun\AssaultRifleLoad.nif'),
    0x14831C:('CombatShotgun',0x214012,'LSAutomatic',r'Weapons\CombatShotgun\CombatShotgunLoad.nif'),
    0x092217:('DoubleBarrelShotgun',0x213FFF,'LSShotgun',r'Weapons\Shotgun\ShotgunLoad.nif'),
    0x0BD56F:('Fatman',0x21400F,'LSFatman',r'Weapons\FatMan\FatManLoad.nif'),
    0x0E5881:('Flamer',0x21400E,'LSFlamer',r'Weapons\Flamer\FlamerLoad.nif'),
    0x0E27BC:('GatlingLaser',0x21400A,'LSLaserGatling',r'Weapons\LaserWeapons\GatlingLaser\GatlingLaserLoad.nif'),
    0x0D1EB0:('GaussRifle',0x21400D,'LSGaussRifle',r'Weapons\GaussRifle\GaussRifleLoad.nif'),
    0x04F46A:('HuntingRifle',0x214001,'LSRifles',r'Weapons\HuntingRifle\HuntingRifleLoad.nif'),
    0x09983B:('LaserGun',0x214008,'LSLaserWeapons',r'Weapons\LaserWeapons\LaserLoad1.nif'),
    0x01DACF:('LaserMusket',0x214009,'LSLaserMusket',r'Weapons\LaserMusket\LaserMusketLoad.nif'),
    0x01F669:('Minigun',0x214006,'LSMinigun',r'Weapons\Minigun\MinigunLoad.nif'),
    0x03F6F8:('MissileLauncher',0x214011,'LSCHeavyGuns',r'Weapons\MissileLauncher\MissileLauncherLoad.nif'),
    0x024F55:('PipeGun',0x214005,'LSPipeWeapons',r'Weapons\HandMade\PipeRifleLoad.nif'),
    0x14D09E:('PipeSyringer',0x213FFD,'LSSyringer',r'Weapons\HandMade\SyringerLoad.nif'),
    0x100AE9:('PlasmaGun',0x214003,'LSPlasmaWeapons',r'Weapons\Plasma\PlasmaLoad.nif'),
    0x0FE268:('RailwayRifle',0x214002,'LSRailwayRifle',r'Weapons\RailwayRifle\RailwayRifleLoad.nif'),
    0x15B043:('SubmachineGun',0x213FFE,'LSSubmachineGun',r'Weapons\CombatShotgun\SubmachinegunLoad.nif'),
}

# Ordinary stock item types also mentioned by stock tutorial, shop and recipe
# scripts. These can supply a name and a model on the course only. Unrecognized
# records, overrides and explicit quest aliases never get this exception.
COMMON_DISPLAY={
    ('fallout4.esm','AMMO'):{
        0x18ABE2:'AmmoCryoCell',0x18ABDF:'Ammo2mmEC',0x0FE269:'AmmoRRSpike',
        0x0FD11C:'AmmoCannonBall',0x0E6B2E:'AmmoFatManMiniNuke',0x0DF279:'AmmoGammaCell',
        0x0CAC78:'AmmoFlamerFuel',0x0CABA3:'AmmoMissile',0x0C1897:'AmmoFusionCell',
        0x09221C:'Ammo44',0x04CE87:'Ammo38Caliber',0x01F66B:'Ammo308Caliber',
        0x01F66A:'Ammo45Caliber',0x01F279:'Ammo50Caliber',0x01F278:'Ammo556',0x01F66C:'Ammo5mm'},
    ('dlccoast.esm','AMMO'):{0x02C8B1:'DLC03_Ammo4570',0x010B80:'DLC03_AmmoHarpoon'},
    ('dlcnukaworld.esm','AMMO'):{0x037897:'DLC04_Ammo_HandmadeRound'},
    ('fallout4.esm','ALCH'):{
        0x10129A:'GrapeMentats',0x0FAFEB:'Melon',0x0F932D:'BeerGwinnettBrew',
        0x0F932C:'BeerGwinnettAle',0x0F932B:'BeerGwinnettLager',0x0F932A:'BeerGwinnettPils',
        0x0F9329:'BeerGwinnettPale',0x04A152:'MirelurkCake',0x0366C4:'bourbon',
        0x0366C1:'Whiskey',0x0366C0:'WaterPurified',0x0366BF:'WaterDirty',
        0x03377B:'Mentats',0x033779:'MedX',0x0330F2:'SugarBombs',
        0x0330F0:'PorknBeans',0x02FBF7:'DandyBoyApples',0x048360:'NukaColaCherry',
        0x04835F:'NukaColaQuantum',0x022792:'BeerGwinnettStout',0x023742:'RadAway',0x024057:'RadX'},
    ('dlccoast.esm','ALCH'):{0x032C2E:'DLC03MirelurkJerky',0x008833:'DLC03Vim'},
    ('dlcnukaworld.esm','ALCH'):{
        0x024544:'DLC04_NukaCola_Victory',0x02453D:'DLC04_NukaCola_Wild',
        0x024538:'DLC04_NukaCola_Quartz',0x024534:'DLC04_NukaCola_Grape',
        0x0138C3:'DLC04_MeatBloodworm'},
    ('fallout4.esm','MISC'):{
        0x1ACC8E:'SensorModule',0x176054:'ChemistrySetCan01',0x154AD3:'BiometricScanner',
        0x154AD2:'CircuitBoardMilitary',0x05A0D9:'Fertilizer',0x059B02:'PrewarMoney'},
    ('fallout4.esm','WEAP'):{0x16498F:'BoxingGlove',0x08C14D:'Baton'},
}

def canonical(owner,local):
    return owner.casefold(),local

def key_of(r):
    return canonical(r.plugin,r.form_id)

def common_display(r,vanilla,mesh,bad,aliases):
    owner=r.plugin.casefold()
    return (r.file.name.casefold()==owner and COMMON_DISPLAY.get((owner,r.group),{}).get(r.form_id)==r.edid
            and not base_reason(r,vanilla,mesh,bad,aliases))

def hazards(sources,aliases=None):
    bad_keywords=set()
    quest_targets=set()
    for src in sources:
        for tag,raw,flags,b in walk(src,{'KYWD','QUST'},{'KYWD','QUST'}):
            if flags&0x20:continue
            if tag=='KYWD':
                if BAD_KEYWORD.search(_text(dict(entries(b)).get(b'EDID',b''))):
                    bad_keywords.add(canonical(*src.resolve(raw)))
                continue
            for field,v in entries(b):
                if field in ALIAS_FIELDS and len(v)==4:
                    target=U.unpack(v)[0]
                    if target and target>>24<=len(src.masters):
                        key=canonical(*src.resolve(target))
                        quest_targets.add(key)
                        if aliases is not None:aliases.add(key)
                elif field==b'VMAD' and len(v)>=6 and v[2:4]==b'\x02\x00':
                    for m in DIRECT_OBJECT.finditer(v):
                        target=U.unpack(m[1])[0]
                        if target and target>>24<=len(src.masters):
                            quest_targets.add(canonical(*src.resolve(target)))
    return bad_keywords,quest_targets

def base_reason(r,vanilla,mesh,bad_keywords,quest_targets):
    if r.flags&0x20 or r.flags&0x800:
        return 'disabled_or_deleted'
    if r.has_vmad:
        return 'base_script'
    if not r.obnd:
        return 'no_bounds'
    ext=[hi-lo for lo,hi in zip(r.obnd[:3],r.obnd[3:])]
    if min(ext)<0 or max(ext)==0 or max(ext)>32767:
        return 'invalid_bounds'
    if not r.modl:
        return 'no_ground_model'
    if BAD_PATH.search(r.modl):
        return 'helper_or_dummy_model'
    if r.group in SCENERY:
        if BAD_SCENE.search(r.edid):
            return 'helper_or_effect'
    else:
        if r.plugin.casefold()=='fallout4.esm' and r.form_id in vanilla:
            return 'already_in_core'
        if not r.has_full:
            return 'no_display_name'
        if r.group=='MISC' and not r.has_cvpa:
            return 'no_valid_components'
        if r.group=='KEYM':
            return 'progression_key'
        if r.flags&4:
            return 'non_playable'
        if not r.edid or BAD_NAME.search(r.edid) or BAD_NAME.search(r.modl):
            return 'special_or_story'
        if 'book_effect' in r.risk_fields or 'interactive_note' in r.risk_fields:
            return 'interactive_readable'
        if 'DEST' in r.risk_fields or 'malformed_keywords' in r.risk_fields:
            return 'destructible_or_bad_keywords'
        if key_of(r) in quest_targets:
            return 'quest_form'
        if any(canonical(owner,number) in bad_keywords for owner,number in r.keyword_ids):
            return 'protected_keyword'
    if not mesh.contains(r.modl):
        return 'mesh_missing'
    return ''

def placements(sources,candidates,quest_targets):
    """Never force a temporary item into persistent storage or include scenery here."""
    owners={s.name.casefold():s.name for s in sources}
    bybase=set(key_of(r) for r in candidates)
    blocks={}
    excluded={}
    counts=Counter()
    linked=set()
    touched={}
    quest_bases=set()
    for s in sources:
        slots=[n.casefold() for n in (*s.masters,s.name)]
        reverse={n:i for i,n in enumerate(slots)}
        watch={reverse[n]<<24|u:(n,u) for n,u in bybase if n in reverse}
        if not watch:continue
        def external(value):
            return (slots[value>>24],value&0xffffff) if value and value>>24<len(slots) else None
        for k,num,flags,b in walk(s,{'CELL','WRLD'},{'REFR','ACHR'}):
            if flags&0x20:
                continue
            if b'XLKR' in b or b'XESP' in b:
                for field,chunk in entries(b):
                    if field not in (b'XLKR',b'XESP') or len(chunk)<4:continue
                    if field==b'XESP':
                        linked.add(external(U.unpack_from(chunk)[0]))
                    else:
                        for off in range(0,len(chunk)-3,4):
                            linked.add(external(U.unpack_from(chunk,off)[0]))
            if k!='REFR':continue
            j=b.find(b'NAME\x04\x00')
            if j<0 or j+10>len(b):continue
            raw_base=U.unpack_from(b,j+6)[0]
            if raw_base not in watch:continue
            data=dict(entries(b))
            if data.get(b'NAME')!=U.pack(raw_base):continue
            base=watch[raw_base]
            ref=external(num)
            if ref is None or not ref[1]:
                excluded[base]='unresolved_reference'
                continue
            # Aggregate conservatively if another selected plugin has an override.
            counts['inventory_references_checked']+=1
            if ref in quest_targets:
                quest_bases.add(base)
            risk=''
            if flags&0x400:
                risk='persistent'
            elif ref in quest_targets:
                risk='quest_reference'
            elif b'VMAD' in data:
                risk='scripted_reference'
            elif LINK_FIELDS.intersection(data)-{b'XLYR'}:
                risk='linked_or_owned_reference'
            elif set(data)-EXTRA_PLACEMENT_FIELDS or flags&~0x40000:
                risk='special_reference'
            if risk:
                counts[risk]+=1
                if flags&0x400 and ref[0] in owners:
                    blocks[ref]=base
                else:
                    excluded[base]=risk
            touched[ref]=base
    for ref in linked & touched.keys():
        if ref not in blocks:
            excluded[touched[ref]]='incoming_link'
    ready=[(owners[p],n,base) for (p,n),base in blocks.items() if base not in excluded]
    return ready,excluded,dict(counts),quest_bases

def weapon_display(r,by_key,vanilla,mesh,bad,aliases):
    """A known static model can stand in for a modular base weapon on the course."""
    owner='fallout4.esm'
    if (r.plugin.casefold()!=owner or r.file.name.casefold()!=owner or r.group!='WEAP'
            or r.form_id not in WEAPON_MODELS):
        return None
    edid,number,static_edid,path=WEAPON_MODELS[r.form_id]
    donor=by_key.get((owner,number))
    if (r.edid!=edid or not donor or donor.group!='STAT' or donor.edid!=static_edid
            or donor.file.name.casefold()!=owner or donor.modl.casefold()!=path.casefold()
            or base_reason(donor,vanilla,mesh,bad,aliases)):
        return None
    proxy=replace(r,obnd=donor.obnd,modl=donor.modl)
    # Tutorials and reward scripts also reference generic weapon types via VMAD.
    # Only these exact ordinary types can bypass that check, never a quest alias.
    if base_reason(proxy,vanilla,mesh,bad,aliases):
        return None
    return proxy,donor

def prepare(sources,records,vanilla,mesh):
    aliases=set()
    bad,quest=hazards(sources,aliases)
    reasons=Counter()
    filtered=[]
    by_key={key_of(r):r for r in records}
    reviewed={}
    for r in records:
        reason=base_reason(r,vanilla,mesh,bad,quest)
        if reason:
            reasons[(r.group,reason)]+=1
            pair=weapon_display(r,by_key,vanilla,mesh,bad,aliases)
            if pair:
                reviewed[key_of(r)]=pair
            elif reason=='quest_form' and common_display(r,vanilla,mesh,bad,aliases):
                reviewed[key_of(r)]=(r,None)
        else:
            filtered.append(r)
    pickup=[r for r in filtered if r.group in ITEMS|JUNK]
    blocked,unsafe,checks,quest_bases=placements(sources,pickup+[r for r,_ in reviewed.values()],quest)
    groups={'junk':[],'items':[],'scenery':[],'display':[]}
    display_sources={}
    for r in filtered:
        reason=unsafe.get(key_of(r))
        if reason:
            reasons[(r.group,reason)]+=1
            key=key_of(r)
            if (reason in DISPLAY_RISKS and key not in quest_bases and r.group not in {'BOOK','NOTE'}
                    and not DISPLAY_STORY.search(r.edid) and not DISPLAY_STORY.search(r.modl)):
                pair=weapon_display(r,by_key,vanilla,mesh,bad,aliases)
                if pair:
                    proxy,donor=pair
                    groups['display'].append(proxy)
                    display_sources[key]=donor
                else:
                    groups['display'].append(r)
            continue
        bucket='junk' if r.group in JUNK else ('items' if r.group in ITEMS else 'scenery')
        groups[bucket].append(r)
    for key,(proxy,donor) in reviewed.items():
        if key in quest_bases or unsafe.get(key) in {'quest_reference','unresolved_reference'}:
            continue
        groups['display'].append(proxy)
        if donor:
            display_sources[key]=donor
    report={k:dict(sorted((reason,count) for (typ,reason),count in reasons.items() if typ==k))
            for k in sorted(GROUPS) if any(kind==k for kind,_ in reasons)}
    return groups,blocked,report,checks,display_sources
