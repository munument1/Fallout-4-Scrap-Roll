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
from extensions import actor_zones
from extensions.catalog import CatalogError,iter_records,sources,entries,GROUPS,ITEMS,SCENERY
from extensions.make_extras import build,form_lists,generate,verify,safe_output,field,z,U,core_ids,CORE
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

def group(label,kind,children):
    payload=b''.join(children)
    return struct.pack('<4sIIIII',b'GRUP',24+len(payload),label,kind,0,0)+payload

def actor_cell(fid,children,persistent=False):
    child=group(fid,8 if persistent else 9,children)
    return rec('CELL',fid,b'')+group(fid,6,[child])

def actor(fid,base,x=0.,y=0.,flags=0):
    return rec('ACHR',fid,field('NAME',U.pack(base))+field('DATA',struct.pack('<6f',x,y,8.,0.,0.,0.)),flags)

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
        self.assertEqual(d['counts'],{'junk':0,'items':0,'scenery':0,'display':1,'blocked':0,
                                      'actors':0,'leveled':0,'worlds':0,'cells':0})
        self.assertEqual(d['zones'],dict(step=4096,interiors=[],exteriors=[]))
        with self.assertRaises(CatalogError):
            self.runbuild(limits={'items':-1})
    def test_actor_search_lists(self):
        game,light,extra=self.files
        # A placed record is a separate identity from its base. Search lists
        # also include scripted and template-only bases without placements.
        self.rows['CELL'].append(actor_cell(0xC00,[actor(0xA10,0xB02)]))
        self.rows['NPC_']=[rec('NPC_',7,field('EDID',z('Player'))),
                           rec('NPC_',0xB03,field('VMAD',bytes(7)),0x40000),
                           rec('NPC_',0xB02,b''),rec('NPC_',0xB01,b'')]
        self.rows['LVLN']=[rec('LVLN',0xB10,b''),rec('LVLN',0xB11,b'')]
        plugin(self.data/game,self.rows,flags=1)
        plugin(self.data/light,{'NPC_':[rec('NPC_',0x01000007,b'')],
                                'LVLN':[rec('LVLN',0x01000031,b'')]},[game],0x201)
        plugin(self.data/extra,{'NPC_':[rec('NPC_',0xB01,b'',0x20),
                                        rec('NPC_',0xB02,field('EDID',z('Changed'))),
                                        rec('NPC_',0x02004678,b'')],
                                'LVLN':[rec('LVLN',0xB10,b'',0x20),
                                        rec('LVLN',0x02004789,b'')]},self.files[:2])
        archive,d=self.runbuild(limits={'junk':1,'items':0,'scenery':0,'display':0})
        self.assertEqual(d['masters'],self.files)
        self.assertEqual(d['light_masters'],[light])
        self.assertEqual((d['lists']['actors'],d['lists']['leveled']),(0x805,0x806))
        expected={'actors':[(game,0xB02),(game,0xB03),(light,7),(extra,0x4678)],
                  'leveled':[(game,0xB11),(light,0x31),(extra,0x4789)]}
        for kind,ids in expected.items():
            self.assertEqual(d[kind],[{'plugin':p,'form_id':i} for p,i in ids])
        with ZipFile(BytesIO(archive)) as f:
            raw=f.read('ScrapRollExtras.esp')
        self.assertIn(b'LNAM\x04\x00'+U.pack(0x01000007),raw)
        self.assertIn(b'LNAM\x04\x00'+U.pack(0x02004789),raw)
        self.assertNotIn(b'Changed',raw)
        # A matching sidecar and binary must still reject a player entry or
        # a bad ordering, even if both were produced by the same faulty writer.
        d['actors'][0]['form_id']=7
        with self.assertRaisesRegex(CatalogError,'player base'):
            verify(generate(d['masters'],d),d)
        d['actors'][0]['form_id']=0xB02
        d['leveled'].reverse()
        with self.assertRaisesRegex(CatalogError,'list order'):
            verify(generate(d['masters'],d),d)
    def test_actor_zones(self):
        game,light,extra=self.files
        self.rows['NPC_']=[rec('NPC_',n,b'') for n in (7,0xB01,0xB02)]
        self.rows['LVLN']=[rec('LVLN',0xB00,b'')]
        self.rows['CELL'].append(actor_cell(0xC10,[actor(0xD00,0xB02),actor(0xD01,0xB02),
                                                    actor(0xD02,0xB01),actor(0xD03,0xB01)]))
        outside=actor_cell(0xC21,[
            actor(0xD10,0xB02,-.125,-4096.,0x40400),actor(0xD11,0xB01,4096.,4096.),
            actor(0xD12,0xB00,4096.,4096.,0x800),actor(0xD13,7),actor(0xD14,0x800),
            actor(0xD15,0xB02,130*4096,0.),actor(0xD16,0xB02,127*4096,-128*4096)],True)
        # References under a missing world or unselected actor must not create lookups.
        self.rows['WRLD']=[rec('WRLD',0xC20,b''),group(0xC20,1,[outside]),
                           group(0xC30,1,[actor_cell(0xC31,[actor(0xD17,0xB02)])])]
        plugin(self.data/game,self.rows,flags=1)
        plugin(self.data/light,{'NPC_':[rec('NPC_',0x01000030,b'')],
            'WRLD':[rec('WRLD',0x01000050,b''),group(0x01000050,1,[
                actor_cell(0x01000051,[actor(0x01000052,0x01000030)])])]},[game],0x201)
        # Move a winning master reference into the new cell, retire another and
        # verify the cell owner is a required master even without visual rows.
        plugin(self.data/extra,{'CELL':[actor_cell(0x02000101,[
            rec('ACHR',0xD02,b'',0x20),actor(0xD03,0xB00)])]},self.files[:2])
        archive,d=self.runbuild()
        self.assertEqual(d['schema'],3)
        self.assertEqual(d['masters'],self.files)
        self.assertEqual(d['worlds'],[dict(plugin=game,form_id=0xC20),dict(plugin=light,form_id=0x50)])
        self.assertEqual(d['cells'],[dict(plugin=game,form_id=0xC10),dict(plugin=extra,form_id=0x101)])
        self.assertEqual(d['zones']['interiors'],[[1],[3]])
        table={(w,x,y):members for w,x,y,members in d['zones']['exteriors']}
        self.assertEqual(len(table),30)
        self.assertEqual(table[0,-2,-2],[1])
        self.assertEqual(table[0,0,0],[3,0,1])
        self.assertEqual(table[0,1,0],[3,0])
        self.assertEqual(table[1,0,0],[2])
        self.assertEqual(table[0,127,-128],[1])
        self.assertNotIn((0,-3,-2),table)
        self.assertNotIn((0,128,-128),table)
        with ZipFile(BytesIO(archive)) as f:
            raw=f.read('ScrapRollExtras.esp')
        self.assertIn(b'ActiveWorld0XM2YM2\0',raw)
        self.assertIn(b'ActiveCell1\0',raw)
        self.assertIn(field('LNAM',U.pack(0x02000101)),raw)
        self.assertIn(field('LNAM',U.pack(0x01000030)),raw)
        self.assertEqual(archive,self.runbuild()[0])
        d['zones']['interiors'][0]=[-1]
        with self.assertRaisesRegex(CatalogError,'membership'):
            generate(d['masters'],d)
        d['zones']['interiors'][0]=[1]
        d['zones']['exteriors'].append(d['zones']['exteriors'][-1])
        with self.assertRaisesRegex(CatalogError,'Duplicate'):
            generate(d['masters'],d)
        d['zones']['exteriors'][-1]=[1,-129,0,[1]]
        with self.assertRaisesRegex(CatalogError,'grid'):
            generate(d['masters'],d)
    def test_actor_zone_id_limits(self):
        _,d=self.runbuild()
        d['actors']=[dict(plugin=self.files[0],form_id=0xB01)]
        d['worlds']=[dict(plugin=self.files[0],form_id=0xC00+i) for i in range(254)]
        d['zones']['exteriors']=[[i,127,127,[0]] for i in range(254)]
        self.assertEqual(list(form_lists(d))[-1][:3],(0xFEFFFF,None,'ActiveWorld253X127Y127'))
        d['worlds'].append(dict(plugin=self.files[0],form_id=0xD00))
        with self.assertRaisesRegex(CatalogError,'dimensions'):
            list(form_lists(d))
        d['worlds'].clear()
        d['zones']['exteriors'].clear()
        d['cells']=[None]*0xF001
        d['zones']['interiors']=[[0]]*0xF001
        with self.assertRaisesRegex(CatalogError,'dimensions'):
            list(form_lists(d))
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
    layout=actor_zones.layout(src,manifest['actors']+manifest['leveled'])
    assert layout==(manifest['worlds'],manifest['cells'],manifest['zones'])
    rank={s.name:i for i,s in enumerate(src)}
    bases=list(iter_records(roots,manifest['selected'],groups={'NPC_','LVLN'}))
    for kind,group in [('actors','NPC_'),('leveled','LVLN')]:
        expected=sorted((rank[r.plugin],r.form_id) for r in bases
                        if r.group==group and (r.plugin.casefold(),r.form_id)!=('fallout4.esm',7))
        assert expected==[(rank[r['plugin']],r['form_id']) for r in manifest[kind]],kind
    print('Search bases',len(manifest['actors']),'NPC_,',len(manifest['leveled']),'LVLN')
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
