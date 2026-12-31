"""Optional session adapter retained for the developer's disposable lab only.

The private game harness is deliberately excluded from this repository.
Use docs/PROBE.md for the equivalent manual run. This module never starts
anything on import, and the build/check commands do not use this module.
"""
import json, re, sys, time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'collector'))
import buildkit as K

FILES=(K.PLUGIN,'ScrapRollCollector - Main.ba2','ScrapRollCollector - Textures.ba2')

def install(path, L):
    OLD=L.RUNTIME
    L.own_lab()
    assert L.idle() and not L.ACTIVE.exists() and not L.TRIAL
    assert path.resolve()==path and path.is_relative_to(ROOT/'build/collect')
    assert all((path/f).is_file() and (path/f).resolve()==path/f for f in FILES)
    old_allowed=L.allowed
    L.allowed=lambda f: f in OLD or old_allowed(f)
    L.RUNTIME=FILES
    L.PLUGINS=(K.PLUGIN,)
    L.TRIAL_FILES={k:path/k for k in FILES}
    L.runtime_manifest=lambda : {k:L.digest(v) for k,v in L.TRIAL_FILES.items()}
    assert set(json.loads((L.LAB/'build.json').read_text('utf8'))).issubset(set(FILES)|set(OLD))
    L.deploy()
    assert all(not (L.DATA/f).exists() for f in OLD)

def go(callback,path=K.OUT/'Probe',size=(1440,810),decorated=False):
    if not __debug__ or not all((ROOT/'test'/n).is_file() for n in ('lab.py','session.py','props.py','play.py')):
        raise RuntimeError('No private harness. Follow docs/PROBE.md in a disposable profile.')
    sys.path.insert(0,str(ROOT/'test'))
    import lab as L
    from session import Session
    install(path, L)
    L.run(lambda ctx:callback(Session(ctx)),size,decorated=decorated)

def write_files(entries,target):
    assert set(entries)==set(FILES)
    target.mkdir(exist_ok=True,parents=True)
    for k,d in entries.items():(target/k).write_bytes(d)

def get(s,name='SRCCollector'):
    text=s.c("sqv "+name)
    rows={k.lower():v.strip() for k,v in re.findall(r"(?m)^\s+(\w+(?:\[\])?) = ([^\r\n]*)",text)}
    if not rows:raise ValueError(text[:260])
    return rows
def ref(row):
    return re.findall(r"\(([0-9A-Fa-f]{8})\)",row)[-1]
def facts(s,keys,tag=None):
    q=get(s)
    data={k:q.get(k) for k in keys.split()}
    if tag:s.note(tag,data)
    return data
def waitfor(s,pred,limit=22,step=.21):
    stop=time.monotonic()+limit
    q=get(s)
    while not pred(q):
        if time.monotonic()>stop:raise AssertionError(("Timeout",str(q)[:620]))
        time.sleep(step);q=get(s)
    return q
def street(s,location="StarlightDriveInExt",p=(-38826,56855,3900),yaw=230):
    from props import arrive
    from play import menus
    arrive(s,location)
    s.c("set gamehour to 15"); s.c("fw 2b52a");s.c("player.stopcombat")
    if p:s.move(p,yaw)
    s.third()
    s.wait(45)
    s.c("player.setangle z "+str(yaw));s.c("player.setangle x 12");s.wait(18)
    s.note("stage",[s.pos(),menus(s)])
