"""Small synthetic plugin tests, plus an independent local output audit."""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile
import zlib

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from extensions.catalog import CatalogError,iter_records,sources,entries,GROUPS,ITEMS,SCENERY
from extensions.make_extras import build,verify,safe_output,field,z,U,core_ids,CORE
from extensions.screen import (MeshIndex,base_reason,hazards,key_of,common_display,
                                weapon_display,WEAPON_MODELS)

def rec(tag,i,b,flags=0):
    if flags&0x40000:
        b=U.pack(len(b))+zlib.compress(b)
    return struct.pack('<4sIIIIHH',tag.encode(),len(b),flags,i,0,131,0)+b

def plugin(path,rows,masters=(),flags=0):
    b=field('HEDR',struct.pack('<fII',1.,len(rows),0x1000))
    for m in masters:
        b+=field('MAST',z(m))+field('DATA',bytes(8))
    out=rec('TES4',0,b,flags)
    for t,contents in rows.items():
        data=b''.join(contents)
        out+=struct.pack('<4sI4sIII',b'GRUP',24+len(data),t.encode(),0,0,0)+data
    path.write_bytes(out)

def model(edid,kind='MISC',name='Thing',path='Props\\Thing.nif',special=b'',component=True,loc=False):
    b=field('EDID',z(edid))+field('OBND',struct.pack('<6h',-1,-2,-3,30,15,14))
    if name:b+=field('FULL',U.pack(0x7788) if loc else z(name))
    if component and kind=='MISC':b+=field('CVPA',struct.pack('<Ii',0x960,1))
    if kind=='ARMO':
        b+=field('MODL',U.pack(0x132))+field('MOD2',z(path))
    else:
        b+=field('MODL',z(path))
    return b+special

def ref(fid,base,special=b'',flags=0):
    return rec('REFR',fid,field('NAME',U.pack(base))+special+field('DATA',bytes(24)),flags)

class Filters(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory(dir=HERE,prefix='inputs-')
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)
        self.data=self.path/'local'
        mesh=self.data/'Meshes/Props'
        mesh.mkdir(parents=True)
        for n in ('Thing','Layer','Ground'):
            (mesh/(n+'.nif')).write_bytes(b'test only, no model included')
        self.catalog=self.path/'core.json'
        self.catalog.write_text(json.dumps({'accepted':1,'items':[{'form':'000820'}]}))
        self.files=['Fallout4.esm','Light.esl','Extra.esp']
        self.rows={'MISC':[
            rec('MISC',0x800,model('Tin'),0x40000),
            rec('MISC',0x801,model('OtherTin')),
            rec('MISC',0x802,model('RareTin',special=field('VMAD',bytes(4)))),
            rec('MISC',0x803,model('NoComponents',component=False)),
            rec('MISC',0x804,model('NoName',name='')),
            rec('MISC',0x805,model('MissingMesh',path='props\\absent.nif')),
            rec('MISC',0x806,model('AttachedTin')),
            rec('MISC',0x807,model('LinkedTin')),
            rec('MISC',0x808,model('UnsafeAlias')),
            rec('MISC',0x809,model('StoryObject')),
            rec('MISC',0x80A,model('BrokenMesh',path='..\\outside.nif')),
            rec('MISC',0x80B,model('ZeroMesh',path='props\\zero.nif')),
            rec('MISC',0x80C,model('MQ201Encoded')),
            rec('MISC',0x80D,model('TinOwned')),
            rec('MISC',0x80E,model('TinFollower')),
            rec('MISC',0x820,model('CoreCatalogMember'))],
            'WEAP':[rec('WEAP',0x840,model('GoodSaber','WEAP')),rec('WEAP',0x841,model('NPCTool','WEAP'),4)],
            'ARMO':[rec('ARMO',0x850,model('Leather','ARMO',path='Props\\Ground.nif')),
                    rec('ARMO',0x851,model('PowerArmorTest','ARMO'))],
            'AMMO':[rec('AMMO',0x860,model('SmokeRounds','AMMO'))],
            'ALCH':[rec('ALCH',0x861,model('Soup','ALCH'))],
            'BOOK':[rec('BOOK',0x862,model('FieldGuide','BOOK')),rec('BOOK',0x863,model('GrantPerk','BOOK',special=field('DNAM',b'\1')))],
            'NOTE':[rec('NOTE',0x864,model('CommonMemo','NOTE'))],
            'KEYM':[rec('KEYM',0x865,model('DoorKey','KEYM'))],
            'STAT':[rec('STAT',0x870,model('RiverRock','STAT',name='')),rec('STAT',0x871,model('TriggerBox','STAT'))],
            'TREE':[rec('TREE',0x872,model('TreeA','TREE',name=''))],
            'FURN':[rec('FURN',0x873,model('Chair','FURN'))],
            'CONT':[rec('CONT',0x874,model('Stash','CONT',special=field('VMAD',bytes(8))))],
            'QUST':[rec('QUST',0x900,field('ALFR',U.pack(0xA04))+field('ALCO',U.pack(0x809)))],
            'CELL':[ref(0xA00,0x800),ref(0xA01,0x800,field('VMAD',bytes(5)),0x400),
                    ref(0xA02,0x806,field('VMAD',bytes(4))),
                    ref(0xA03,0x807,field('XESP',bytes(8))),ref(0xA04,0x808),
                    ref(0xA05,0x80D,field('XOWN',U.pack(0x84))),
                    ref(0xA06,0x80E),ref(0xA07,0x870,field('XLKR',U.pack(0xA06)),0x400)]}
        plugin(self.data/'Fallout4.esm',self.rows,flags=1)
        plugin(self.data/'Light.esl',{'MISC':[rec('MISC',0x01000023,model('TinyID',loc=True))]},['Fallout4.esm'],0x281)
        plugin(self.data/'Extra.esp',{'MISC':[rec('MISC',0x02008567,model('OrdinaryTin')),
                   rec('MISC',0x801,model('ChangedTin',path='Props\\Layer.nif'))]},self.files[:2])
    def runbuild(self,files=None,**opts):
        return build(self.data,files or self.files,catalog=self.catalog,**opts)

    def test_lists_and_ids(self):
        z1,d=self.runbuild()
        self.assertEqual(d['masters'],self.files)
        self.assertEqual(d['light_masters'],['Light.esl'])
        self.assertEqual([r['form_id'] for r in d['junk']],[0x800,0x801,0x23,0x8567])
        self.assertEqual([r['form_id'] for r in d['blocked']],[0xA01])
        self.assertEqual([r['form_id'] for r in d['items']],[0x840,0x850,0x860,0x861,0x862,0x864])
        self.assertEqual([r['form_id'] for r in d['scenery']],[0x870,0x872,0x873])
        self.assertEqual(d['lists']['display'],0x804)
        self.assertEqual([r['form_id'] for r in d['display']],[0x806,0x807,0x80D,0x80E])
        self.assertEqual(d['display_sources'],{})
        self.assertFalse(d['scenery'][0]['has_full'])
        self.assertEqual(d['items'][1]['modl'],'Props\\Ground.nif')
        self.assertEqual(d['junk'][1]['edid'],'ChangedTin')
        self.assertEqual(d['junk'][1]['plugin'],'Fallout4.esm')
        with ZipFile(BytesIO(z1)) as f:
            self.assertEqual(f.namelist(),['ScrapRollExtras.esp'])
            esp=f.read(f.namelist()[0])
        self.assertIn(b'LNAM\x04\x00'+U.pack(0x01000023),esp)
        self.assertIn(b'LNAM\x04\x00'+U.pack(0x02008567),esp)
        self.assertNotIn(b'.nif',esp)
        self.assertEqual(z1,self.runbuild()[0])
        with self.assertRaises(CatalogError):
            verify(esp[:-1],d)
    def test_caps_and_discovery(self):
        rows=list(iter_records(self.data,self.files,groups=['STAT','MISC']))
        self.assertTrue(any(r.has_vmad for r in rows))
        self.assertTrue(any(r.file.name=='Extra.esp' and r.plugin=='Fallout4.esm' for r in rows))
        _,d=self.runbuild(limits={'junk':1,'items':0,'scenery':1})
        self.assertEqual(d['masters'],['Fallout4.esm'])
        self.assertEqual(len(d['scenery']),1)
        _,d=self.runbuild(limits={'junk':0,'items':0})
        self.assertEqual(d['blocked'],[])
        _,d=self.runbuild(limits={'junk':0,'items':0,'scenery':0,'display':1})
        self.assertEqual(d['counts'],{'junk':0,'items':0,'scenery':0,'display':1,'blocked':0})
        with self.assertRaises(CatalogError):
            self.runbuild(limits={'items':-1})
    def test_display_donors_and_quest_aliases(self):
        name,donor,static_name,path=WEAPON_MODELS[0x4822]
        local=self.data/'Meshes'/Path(path.replace('\\','/'))
        local.parent.mkdir(parents=True)
        local.write_bytes(b'synthetic metadata test only')
        self.rows['WEAP'].append(rec('WEAP',0x4822,model(name,'WEAP',path='Weapons\\Dummy.nif')))
        self.rows['STAT'].append(rec('STAT',donor,model(static_name,'STAT',path=path,name='')))
        self.rows['ALCH'].append(rec('ALCH',0x23742,model('RadAway','ALCH')))
        vmad=b'\5\0\2\0\0\0'+b''.join(b'\0\0\xff\xff'+U.pack(n) for n in (0x4822,0x23742))
        self.rows['QUST'].append(rec('QUST',0x901,field('VMAD',vmad)))
        plugin(self.data/'Fallout4.esm',self.rows,flags=1)
        _,m=self.runbuild()
        i=next(i for i,r in enumerate(m['display']) if r['form_id']==0x4822)
        self.assertEqual(m['display'][i]['modl'],path)
        self.assertEqual(m['display_sources'][str(i)]['form_id'],donor)
        self.assertIn(0x23742,[r['form_id'] for r in m['display']])
        self.assertFalse({0x4822,0x23742}.intersection(r['form_id'] for r in m['items']))
        self.rows['QUST'].append(rec('QUST',0x902,field('ALCO',U.pack(0x4822))+field('ALCO',U.pack(0x23742))))
        plugin(self.data/'Fallout4.esm',self.rows,flags=1)
        _,m=self.runbuild()
        self.assertFalse({0x4822,0x23742}.intersection(r['form_id'] for r in m['display']))
        self.assertEqual(m['display_sources'],{})
    def test_avoid_aliases_hidden_by_other_placements(self):
        self.rows['CELL']+=[ref(0xA08,0x808,field('VMAD',bytes(5))),ref(0xA09,0x80D,flags=0x400)]
        self.rows['QUST'].append(rec('QUST',0x909,field('ALFR',U.pack(0xA09))))
        plugin(self.data/'Fallout4.esm',self.rows,flags=1)
        _,d=self.runbuild()
        self.assertFalse({0x808,0x80D}.intersection(r['form_id'] for r in d['display']))
    def test_precedence_and_deletion(self):
        top=self.path/'top'
        top.mkdir()
        plugin(top/'Extra.esp',{'MISC':[rec('MISC',0x801,b'',0x20)]},self.files[:2])
        rows=list(iter_records([self.data,top],self.files,['MISC']))
        self.assertNotIn(0x801,[r.form_id for r in rows])
        self.assertNotIn(0x8567,[r.form_id for r in rows])
    def test_bad_inputs(self):
        for names in ([],['No.esp'],['../Extra.esp'],self.files[::-1],['Extra.esp','Extra.esp']):
            with self.assertRaises(CatalogError):sources(self.data,names)
        with self.assertRaises(CatalogError):list(entries(b'XYZ'))
        with self.assertRaises(CatalogError):safe_output(self.data/'out',self.data)
        plugin(self.data/'Bad.esp',{'MISC':[rec('MISC',0x01001010,model('InvalidLight'))]},['Fallout4.esm'],0x200)
        with self.assertRaises(CatalogError):list(iter_records(self.data,['Fallout4.esm','Bad.esp']))
    def test_extended_subrecord(self):
        b=field('XXXX',U.pack(70000))+b'TEST\0\0'+bytes(70000)
        self.assertEqual(list(entries(b)),[(b'TEST',bytes(70000))])

def audit(directory,roots):
    manifest=json.loads((directory/'ScrapRollExtras.json').read_text('utf-8'))
    archive=(directory/'ScrapRollExtras.zip').read_bytes()
    assert hashlib.sha256(archive).hexdigest()==manifest['zip_sha256']
    with ZipFile(BytesIO(archive)) as zipfile:
        assert zipfile.namelist()==['ScrapRollExtras.esp']
        raw=zipfile.read(zipfile.namelist()[0])
    assert hashlib.sha256(raw).hexdigest()==manifest['esp_sha256']
    verify(raw,manifest)
    src=sources(roots,manifest['selected'])
    mesh=MeshIndex(roots,src)
    aliases=set()
    bad,quest=hazards(src,aliases)
    vanilla=core_ids(CORE)
    items={key_of(r):r for r in iter_records(roots,manifest['selected'])}
    included=set()
    display_donors=set()
    for name,types in [('junk',{'MISC'}),('items',ITEMS-{'KEYM'}),('scenery',SCENERY),
                       ('display',{'MISC','WEAP','ARMO','AMMO','ALCH','INGR'})]:
        for i,r in enumerate(manifest[name]):
            base=items[(r['plugin'].casefold(),r['form_id'])]
            assert r['group']==base.group and base.group in types
            assert base.edid==r['edid'] and base.has_full==r['has_full']
            if name=='display' and str(i) in manifest['display_sources']:
                proxy,donor=weapon_display(base,items,vanilla,mesh,bad,aliases)
                meta=manifest['display_sources'][str(i)]
                assert (meta['plugin'],meta['form_id'],meta['group'],meta['edid'])==(donor.plugin,donor.form_id,'STAT',donor.edid)
                assert proxy.modl==r['modl'] and list(proxy.obnd)==r['obnd']
                display_donors.add(str(i))
            else:
                assert base.modl==r['modl'] and list(base.obnd)==r['obnd']
                reason=base_reason(base,vanilla,mesh,bad,quest)
                assert not reason or (name=='display' and reason=='quest_form' and common_display(base,vanilla,mesh,bad,aliases))
            assert not base.has_vmad and not base.flags&0x20
            if name=='junk':assert base.has_full and base.has_cvpa
            if name!='scenery':assert base.has_full and not base.flags&4
            if name=='scenery' and not base.has_full:assert not r['has_full']
            assert (base.plugin,base.form_id) not in included
            included.add((base.plugin,base.form_id))
    assert display_donors==set(manifest['display_sources'])
    print('Validated',len(included),'unique eligible forms,',len(manifest['blocked']),'persistent exclusions.')
    print('Master count',len(manifest['masters']),'light',len(manifest['light_masters']))

if __name__=='__main__':
    if not __debug__:raise SystemExit('Run without -O for audit assertions')
    p=argparse.ArgumentParser()
    p.add_argument('--audit',type=Path)
    p.add_argument('--data',action='append',type=Path)
    a=p.parse_args()
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Filters))
    if not result.wasSuccessful():raise SystemExit(1)
    if a.audit:
        if not a.data:p.error('Pass --data for a local audit')
        audit(a.audit,a.data)
