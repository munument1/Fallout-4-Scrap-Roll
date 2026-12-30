"""Fine architectural details registered to the removable Boston Street lots.

Call register(plan) after Plan.specials() and before Plan.houses(). No new lot,
collision, scripted actor, asset copy or archive access is involved. All source
selection uses enabled references in the caller's coordinate survey.
"""
from __future__ import annotations

from math import cos, sin
import re


# One pivot from each assembled building. In particular the height datum for
# Trinity comes from the elevated foundation, not the surrounding road.
_ANCHOR = {
    "hospital": 0x1C9A41, "fusion": 0x1D4AA0, "trinity_tower": 0x1CA31B,
    "hub": 0x1C9A39, "custom_house": 0x019BB4,
}
_LIMIT = {"hospital": 93, "fusion": 89, "trinity_tower": 94, "hub": 74}
assert sum(_LIMIT.values()) <= 350
_WINDOW = re.compile(r"HitExtAWindow[ABCDE](?:Tall)?(?:Long)?0[1-3]$")
_TRIM = re.compile(r"HitExtAWallTrim(?:Long)?0[1-7]$")
_CROWN = {"HitExtRoofAWindowA01","HitExtRoofAWindowABroken01"}
_MAST = re.compile(r"HitExt(?:StrutureMassFusion|ElevatorMFStructure)0[123]$")
_PANE_RELIEF = 3.5


def _axis(p):
    return round(p.x),round(p.y),round(p.z),round(p.yaw)%360


def _hospital(p,datum):
    """Two surviving pylons, the transverse lintel and its broken outer bays."""
    x,y,z,a = _axis(p)
    e = p.edid
    x0,_,z0,x1,_,_ = p.world_bounds
    # Check the entire bounding box. Leave open both decks, the outer steel
    # cantilevers and a safety margin for the narrow relief on the screens.
    if z0 < datum+2723 and x1 > 19281-4 and x0 < 21551+4:
        return
    if not 17918 <= x <= 22274 or not -26534 <= y <= -25212:
        return
    if a==0:
        outer = y in (-26496,-26368)
    elif a==180:
        outer = y in (-25216,-25344)
    elif a==90:
        outer = x in (22016,22272)
    elif a==270:
        outer = x in (17920,18432)
    else:
        return
    if not outer:
        return
    if _WINDOW.fullmatch(e):
        return 0
    if e.startswith("HitExtACornerDWindowE01") and not e.endswith("Frame"):
        return 1
    if _TRIM.fullmatch(e):
        return 2
    if e in ("HitExtAWallCapBottomLong01","HitExtAWallCapBottomLongDmg01",
             "HitExtAWallTallLongDmg02","HitExtAWallTallLongDmg01Full"):
        return 3
    if e in ("HitExtACornerATall01","HitExtACornerAShort01","HitExtACornerATallDmg01",
             "HitExtACornerATallDmg02","HitExtAWallTallLong01","HitExtAWallLong01",
             "HitExtAWallTall01","HitExtAWallTall01Full","HitExtAWallCapTrimTall01"):
        return 4
    if e.startswith(("HitExtAWallDmgPanels","HitExtAWallLongDmgPanels")) and z>=3496:
        return 5


def _fusion(p,datum):
    """Continuous structural ribs, elevator runs, belt courses and crown."""
    x,y,z,a = _axis(p)
    e = p.edid
    if _MAST.fullmatch(e):
        return 0
    if z<2380 or a not in (0,90,180,270):
        return
    if e in _CROWN or _WINDOW.fullmatch(e):
        return 1
    if z==7168 and e.startswith("HitExtATransitionC") and (
            "Custom" in e or (a==90 and x>=20192) or (a==270 and x==18848)):
        return 2
    if _TRIM.fullmatch(e) and z in (2432,6656):
        return 3
    if z==9088 and e.startswith("HitExtCurveA"):
        return 4
    if e=="HitExtACornerBWindowA01" and z>=6144:
        return 5
    if e.startswith("HitExtAWallTrimLong") and z in (3328,4096,6912,7040):
        return 6


def _trinity(p,datum):
    """Tall registered window stacks, projecting sunshades and roof lantern."""
    x,y,z,a = _axis(p)
    e = p.edid
    if z<1800:
        return
    if e=="HitExtADecorATall01" and y==-23489:
        return 0
    outer = ((a==0 and abs(y+25057)<=2) or (a==180 and abs(y+23521)<=2)
             or (a==90 and abs(x-4403)<=2) or (a==270 and abs(x-2867)<=2))
    if not outer:
        return
    if e in _CROWN or e.startswith("HitExtBrisoleA"):
        return 0
    if _WINDOW.fullmatch(e) and z>=2380:
        return 1
    if e.startswith("HitExtATrimVBTall") and z>=4000 and a==0:
        return 2
    if _TRIM.fullmatch(e) and z in (2636,5196,7756):
        return 3


def _hub(p,datum):
    """Hub 360's wrapping upper stories and stepped east and south faces."""
    x,y,z,a = _axis(p)
    if z<1500 or a not in (0,90,180,270):
        return
    e = p.edid
    if e.startswith("HitExtCanopyA") and z in (3660,4204):
        return 0
    if e=="HitExtACornerAWindowE01":
        return 1
    if _WINDOW.fullmatch(e):
        if z>=4600 or (a==0 and y==-20584) or (a==90 and x in (22850,23362)):
            return 1
        if e.endswith("Long01") or "Tall" in e:
            return 2
    if e.startswith("HitExtATransitionD") and y==-20584 and z>=4684:
        return 3
    if _TRIM.fullmatch(e) and z>=4684:
        return 4


_RULE = {"hospital":_hospital,"fusion":_fusion,"trinity_tower":_trinity,"hub":_hub}


def _candidates(plan,key,anchor,datum):
    x0,y0,z0,x1,y1,z1 = anchor.world_bounds
    rule = _RULE[key]
    pool = []
    for p in plan.survey.placements((x0-64,y0-64,x1+64,y1+64),("architecture","landmark")):
        if (p.ref in plan.used or p.disabled or p.enable_parent or p.kind!="STAT"
            or not p.edid.startswith("HitExt") or p.base not in plan.inv):
            continue
        if not (x0-64<=p.x<=x1+64 and y0-64<=p.y<=y1+64 and z0<=p.z<=z1+32):
            continue
        entry = plan.inv[p.base]
        if not entry.model.casefold().startswith("architecture/buildings/hightech/"):
            continue
        rank = rule(p,datum)
        if rank is not None:
            pool.append((rank,-round(p.z),p.ref,p))
    result,seen = [],set()
    for _,_,_,p in sorted(pool):
        pivot = p.base,_axis(p)
        if pivot not in seen:
            seen.add(pivot)
            result.append(p)
            if len(result)>=_LIMIT[key]:
                break
    return result


def _full(plan,row):
    """Use one full model per detail at every distance, avoiding a second pair."""
    if "near" in row:
        row["model"] = row.pop("near")
        plan.counts["installed_lod"] -= 1
        plan.counts["installed_full"] += 1


def _relief(p):
    # These original single-sided panels have effectively zero depth.
    # The tiny outward separation preserves their XY bay and exact course Z.
    if _WINDOW.fullmatch(p.edid) or _TRIM.fullmatch(p.edid):
        return _PANE_RELIEF
    if p.edid.startswith("HitExtAWall") and p.bounds[4]==p.bounds[1]:
        return _PANE_RELIEF
    return 0.


def register(plan):
    """Enrich the existing City features in place. Return added part counts."""
    if not plan.city or plan.counts.get("facade_details",0):
        return {}
    added = {}
    for feature in plan.features:
        key = feature.key
        if key not in _ANCHOR or key in added or not feature.instances:
            continue
        anchor = plan.survey.get(_ANCHOR[key])
        if not anchor:
            continue
        root = next((a for a in feature.instances if a["source"]==anchor.base),None)
        if not root:
            continue
        if key=="custom_house":
            # Its clock shaft and crown already use their full unique models.
            # Only the portico was falling back to a simplified building LOD.
            _full(plan,root)
            added[key] = 0
            continue
        datum = anchor.z-(root["xyz"][2]-plan.deck(feature.x,feature.y))/plan.s
        parts = _candidates(plan,key,anchor,datum)
        start = len(feature.instances)
        plan.place(feature,parts,base_z=datum)
        rows = feature.instances[start:]
        if len(rows)!=len(parts):
            raise ValueError(f"Incomplete accent assembly for {feature.title}")
        for p,row in zip(parts,rows):
            _full(plan,row)
            relief = _relief(p)*plan.s
            if relief:
                row["xyz"][0] -= relief*sin(p.rz)
                row["xyz"][1] -= relief*cos(p.rz)
        added[key] = len(rows)
        plan.counts["facade_details"] += len(rows)
    return added
