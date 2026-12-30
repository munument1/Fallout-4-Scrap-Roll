"""Generate an explicit whitelist from Fallout4.esm, without distributing its assets.
No game display strings are embedded. The loaded game resolves names and models.
"""
from pathlib import Path
import re,struct,os,json,math
from esm import recs,subs
ROOT=Path(__file__).resolve().parents[1]
DATA=Path(os.environ.get("FALLOUT4_DATA",r"C:\Program Files (x86)\Steam\steamapps\common\Fallout 4\Data"))
TYPES=[
"""TinCan01 TinCan02 TinCan03 PrewarTincan01 CoffeeCup01 CoffeeCup01clean Teacup01 DuctTape01 DuctTapeMilitary Baseball Baseball_PreWar Soap Chalk01 Pen01 Pencil CigarBox CigarettePack ShotGlass01 Ashtray01 Ashtray_PreWar Lighter WatchGold WatchSilver VacuumTube Lightbulb Lightbulb_Broken Fuse Toothpaste Toothbrush BabyRattle ToyWoodenBlock01 ToyWoodenBlock02 ToyWoodenBlock03 ToyWoodenBlock04"""+' '+' '.join(f"PoolBall{i:02}" for i in range(1,16)),
"""BeerBottleEmpty01 NukaColaEmpty MilkBottleEmpty BabyBottleDirty01 BabyBottleDirty02 ToyCar ToyCar_PreWar OilCan01 AlarmClock AlarmClock_Rare TeacupSaucer01 Fork_01_Plastic Spoon_01_Plastic Spoon_02_StainlessSteel Fork_02_StainlessSteel Spoon_03_Silver Knife_01_Plastic Knife_02_StainlessSteel DrinkingGlass01CleanShortMisc DrinkingGlass01CleanTallMisc Glass_Generic Glass_Generic_Prewar ChemistrySetBeaker01 ChemistrySetBeaker02 Wonderglue Clothespin Beaker Beaker02 MagnifyingGlass Hairbrush_01 Hairbrush_02_Silver Scissors BottleEmpty01 BottleEmpty02 BottleEmpty03 BottleEmpty04 Ashtray01_Filled""",
"""Toaster_01_PostWar Toaster_01_Prewar Clipboard01 Clipboard_Prewar01 Telephone01 Camera Camera_Clean SilverLocket CatBowl DogBowl DogBowl_PreWar TeaPot ClothingIron Wrench03 LabBeaker ToyRocketship ToyAlien OilCan01_PreWar HotPlate BeerGlassGwinnett01 Teapot BeerBottleEmpty01 AbraxoCleaner WonderglueLarge ToyTruck01 ToyTruck_PreWar01 GlassPitcher01 Spoon_Wooden BeerGwinnettPilsEmpty01 BeerGwinnettAleEmpty01 BottleEmptyWine01 BottleEmptyWhiskey01 BottleEmptyVodka01 BottleEmptyBourbon01 Turpentine CookingOil KitchenScale EggTimer ScrewDriver01 AlarmClock_Rare TeddyBear TeddyBearClean""",
"""BasketBall01 Kickball01 CoffeePot01 CoffeePot01clean PaintCanFull PaintCanEmpty PaintCanYellow PaintCanBlue EnamelBucket01 Plate_01_Plastic Plate_02_Dinner Plate_02_DinnerClean Plate_03_Silver Bowl_01_Plastic Bowl_02_Ceramic Bowl_03_Glass Bowl_Generic Bowl_Generic_Prewar Wrench02 Wrench01 Hammer01 Blowtorch OvenMitt BowlingBall01 Hammer01_PreWar BunsenBurner AutomotiveHubCap01 Ladle Spatula Typewriter Typewriter_Rare OilLamp_Off BoardGame01 CuttingBoard CafeteriaTray TVdinnerTray""",
"""DeskFanOffice01 DeskFanOfficeOff01 PrewarDeskFanOffice01 MetalBucket MetalBucket_PreWar Chessboard ShotGlassSet ShoppingBasket Globe01 Globe_02_ruined Globe_02_clean GasCanister BowlingPin01 BowlingPin02 CookingPan01 CookingPot01 Microscope Plunger HighPoweredMagnet MakeshiftBattery01 AntiFreeze Coolant01 SmithingToolHammer01A SmithingToolHammer02 SmithingToolTongs01 SurgicalTray01 BigPot""",
"""FireExtinguisher01 LifePreserver01 Broom01 Broom01_PreWar Shovel01 Mop Hoe FishingRod Yardstick PoolBallCue Pillow_01_Straw Pillow_02_Comfy Weight01_Dumbbell01_20lb Weight01_Barbell03_40lb Weight01_Barbell01_80lb"""]
def N(x):return ('%.5f'%x).rstrip('0').rstrip('.')+'.0f' if int(x)==x else ('%.5f'%x).rstrip('0')+'f'
def vec(v):return '{'+','.join(map(N,v))+'}'
def build():
    wanted={};rows=[];seen=set()
    for grade,words in enumerate(TYPES):
        for name in words.split():wanted.setdefault(name.lower(),grade)
    for sig,num,flags,ver,b in recs(DATA/'Fallout4.esm',{'MISC'}):
        d=dict(subs(b));ed=d.get('EDID',b'')[:-1].decode('ascii','replace');idx=ed.lower()
        if idx not in wanted or not {'CVPA','FULL','MODL','OBND'}<=d.keys() or 'VMAD' in d or flags&0x20:continue
        grade=(2,3,4,6,7,8)[wanted[idx]]; box=struct.unpack('<6h',d['OBND']); ext=[hi-lo for hi,lo in zip(box[3:],box[:3])]
        if min(ext)<0 or max(ext)>160:continue
        if grade<=3 or idx=='poolballcue':
            if max(ext)<=6:grade=0
            elif max(ext)<=9 or any(q in idx for q in ('fork_','spoon_','knife_','pencil','pen01','toothbrush','chalk01','scissors')):grade=1
            elif max(ext)<=12:grade=2
            else:grade=3
        pivot=[(hi+lo)/2 for hi,lo in zip(box[3:],box[:3])]
        ordered=sorted(ext);axis=[0,0,0];axis[ext.index(max(ext))]=1
        aspect=ordered[2]/max(1,ordered[1])
        islong=any(x in idx for x in ('broom','shovel','fishingrod','mop','yardstick','extinguisher','wrench','hammer','screwdriver','plunger','bowlingpin','hoe'))
        length=1 if islong else min(1,max(0,(aspect-1.8)/2.4))
        # A few tools are diagonally authored in their local frame.
        if 'broom' in idx:axis=[0,.693,.721]
        if 'fanoffice' in idx:length=.36
        radius=max(3.,max(ext)*.51)
        if islong and max(ext)<19:length*=.55
        rows.append((num,grade,pivot,round(radius,3),axis,round(length,3),max(0,pivot[2]-box[2]),ed))
        seen.add(idx)
    assert len(rows)>120
    text=['// Generated by tools/catalog.py. Form IDs are selectors, never display names.','#pragma once','#include "roll.hpp"','namespace roll {','inline constexpr Item clutter[]{']
    for num,g,piv,siz,axis,slim,floor,name in sorted(rows):
        text.append(f'    {{0x{num:06x},{g},{vec(piv)},{N(siz)},{vec(axis)},{N(slim)},{N(floor)}}},')
    text+=['};','inline const Item* findItem(std::uint32_t id){','    const auto* end=std::end(clutter);','    auto it=std::lower_bound(std::begin(clutter),end,id,[](const Item& v,auto x){return v.form<x;});','    return it!=end && it->form==id ? it : nullptr;','}','} // namespace roll','']
    if (ROOT/'src').is_dir():(ROOT/'src/catalog.hpp').write_text('\n'.join(text),'utf8')
    report=dict(accepted=len(rows),tiers=[sum(r[1]==i for r in rows)for i in range(9)],
        unlisted=sorted(set(wanted)-seen),items=[dict(form=f'{u:06X}',tier=g,edid=e,long=l)for u,g,_,_,_,l,_,e in sorted(rows)])
    (ROOT/'qa/catalog.json').write_text(json.dumps(report,indent=1),'utf8')
    print('Items',len(rows),'Per tier',report['tiers'],'Unavailable',report['unlisted'])
if __name__=='__main__':build()
