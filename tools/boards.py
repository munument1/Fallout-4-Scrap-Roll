"""Compile the two local Commonwealth scale maps and the final Earth course."""
from contextlib import redirect_stdout
from io import StringIO
import math
import re
from unittest.mock import patch
from kit import DATA, MOD, QA, save, put
import models_qa as qa

STAGES = ("City", "Relief", "Earth")
GATES = (24, 650, 16000)
DIRECT = DATA / "Meshes" / MOD


def serialize(m, *, quiet=False):
    name=m.name
    assert not m.hits
    put(DIRECT/(name+'.nif'),m.compile())
    with patch.dict(qa.GENERATORS,{name:lambda:m}):
        if quiet:
            with redirect_stdout(StringIO()):
                row=qa.check(name)
        else:
            row=qa.check(name)
    row["box"]=[math.floor(v) for v in row['bounds'][0]]+[math.ceil(v) for v in row['bounds'][1]]
    assert all(-32750 <= v <= 32750 for v in row["box"])
    assert row["triangles"] and row["draws"] <= 32
    assert row["triangles"]==row["authored"],name
    return row


def assemble(data=None):
    import harbor_city, board_earth
    assert tuple(board_earth.BOSTON) == (-4372,5543)
    report = dict(axes="East, north, up. Add the per-model origin to each vertex.",
                  scope="Serialized custom meshes and installed model dependencies. The cells have separate supports.",
                  stages={}, models={})
    survey,ter,inv,prepared,catalog=harbor_city.context(data)
    qa.check_material.cache_clear()
    active=set()
    for stage, gate in zip(STAGES,GATES):
        summary=dict(diameter_m=gate,names=[],triangles=0,draws=0,lots=0,
                     placed_models=0,paired_models=0,stationary_triangles=0,stationary_draws=0)
        low, high = [0.]*3, [0.]*3
        meshes=(harbor_city.make(stage,survey,ter,inv,prepared.pop(stage),catalog,summary)
                if stage!="Earth" else board_earth.make())
        for m in meshes:
            name=m.name
            assert re.fullmatch('Map'+stage+r'[A-Za-z0-9_]*',name) and name not in active
            active.add(name)
            pickup=getattr(m,"pickup",None)
            try:
                row=serialize(m,quiet=bool(pickup))
                fixed=row
                if pickup:
                    row["origin"]=m.origin
                    row["pickup"]=pickup
                    summary["lots"]+=1
                    if m.plate is not None:
                        assert m.plate.name not in active and m.instances
                        active.add(m.plate.name)
                        fixed=serialize(m.plate,quiet=True)
                        row.update(plate=m.plate.name,plate_sha256=fixed["sha256"],
                                   instances=m.instances)
                        summary["placed_models"]+=len(m.instances)
                        summary["paired_models"]+=sum("near" in r for r in m.instances)
                    if summary["lots"]%200==0:
                        print(stage,summary["lots"],"lots audited",flush=True)
            except Exception:
                print("Error serializing",name,pickup,flush=True)
                raise
            origin=row.get("origin",(0.,0.,0.))
            low=[min(a,b+c) for a,b,c in zip(low,origin,row["bounds"][0])]
            high=[max(a,b+c) for a,b,c in zip(high,origin,row["bounds"][1])]
            summary["names"].append(name)
            for key in ("triangles","draws"):
                summary[key]+=row[key]
                summary["stationary_"+key]+=fixed[key]
            report["models"][name]=row
        assert all(x < -12300 and y > 12300 for x,y in zip(low[:2],high[:2]))
        assert 1<=len(summary["names"])-summary["lots"]<=32
        assert summary["triangles"]<600000 and summary["draws"]<10000
        summary.update(bounds=[low,high])
        report['stages'][stage]=summary
        print(stage,{k:v for k,v in summary.items() if k not in ("names","survey")},flush=True)
    survey.close()
    save(QA/'boards.json',report)
    for stage in STAGES:
        for f in DIRECT.glob('Map'+stage+'*.nif'):
            if f.stem not in active:
                assert f.is_file() and not f.is_symlink() and f.resolve().parent == DIRECT.resolve()
                f.unlink()
    return report

if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    # The material library is immutable during this single assembly. Verify
    # every unique chain once, keeping per-shape mesh checks independent.
    from functools import lru_cache
    with patch.object(qa,"check_material",lru_cache(None)(qa.check_material)):
        r=assemble()
    print(len(r["models"]),"meshes",sum(e["triangles"] for e in r["models"].values()),"triangles")
