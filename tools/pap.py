"""Compile the arcade scripts against verified, local game and F4SE signatures."""
from pathlib import Path as P
import os, shutil, struct, subprocess, tempfile, re
from ba2 import BA2
from pex import Pex
ROOT=P(__file__).resolve().parents[1]
DATA=P(os.environ.get("FALLOUT4_DATA",r"C:\Program Files (x86)\Steam\steamapps\common\Fallout 4\Data"))
SE=P(os.environ.get("F4SE_SCRIPTS",DATA/"Scripts"))
CAP=P(os.environ.get("CAPRICA") or shutil.which("Caprica.exe") or "Caprica.exe")
S=ROOT/"papyrus"
OUT=ROOT/"build/Arcade"
API={
    "ScriptObject":"OnInit OnKeyDown OnKeyUp OnTimer StartTimer CancelTimer RegisterForDistanceLessThanEvent UnregisterForDistanceEvents OnDistanceLessThan RegisterForKey UnregisterForKey RegisterForRemoteEvent UnregisterForRemoteEvent CallFunctionNoWait RegisterForMenuOpenCloseEvent OnMenuOpenCloseEvent",
    "Quest":"OnQuestInit OnQuestShutdown IsRunning IsStageDone SetStage Stop",
    "MQ101QuestScript":"","Weather":"EnableAmbientParticles",
    "Form":"GetFormID GetName GetWorldModelPath",
    "VisualEffect":"Play Stop","TextureSet":"","Keyword":"","Actor":"IsAIEnabled SetHeadTracking SetRestrained GetActorBase GetLeveledActorBase IsSneaking StartSneaking SetNotShowOnStealthMeter GetWornItemMods DrawWeapon SetAlpha SetHasCharGenSkeleton ChangeAnimArchetype ChangeAnimFlavor IsWeaponDrawn GetWornItem IsBleedingOut IsUnconscious IsDead GetSitState IsGhost SetGhost HasPerk AddPerk RemovePerk IsInCombat StopCombat StopCombatAlarm OnPlayerLoadGame EquipItem UnequipItem IsEquipped IsInScene IsInPowerArmor GetRace",
    "ActorBase":"","ObjectMod":"","Weapon":"","Race":"","Armor":"","Perk":"","ActorValue":"","MiscObject":"","WorldSpace":"","Location":"",
    "GlobalVariable":"GetValue SetValue","FormList":"Find GetAt GetSize HasForm AddForm Revert","Message":"Show",
    "Cell":"IsInterior IsAttached",
    "MusicType":"Add Remove",
    "ObjectReference":"IsCreated SetValue GetInventoryItems AttachModToInventoryItem FindAllReferencesWithKeyword OnActivate OnLoad OnUnload OnCellAttach Lock IsLocked GetOpenState SetOpen Is3DLoaded GetAngleX GetAngleY GetAngleZ GetAnimationVariableBool GetPositionX GetPositionY GetPositionZ GetScale SetAngle SetPosition SetScale TranslateTo StopTranslation MoveTo PlaceAtMe PlaceAtNode GetParentCell HasNode AttachTo BlockActivation GetWorldSpace IsDisabled IsDeleted IsDestroyed GetCurrentDestructionStage EnableNoWait Enable DisableNoWait Disable Delete GetBaseObject GetDisplayName GetItemCount AddItem RemoveItem HasDirectLOS GetValue ModValue FindAllReferencesOfType GetDistance GetWidth GetLength GetHeight GetMass GetContainer IsQuestItem GetActorOwner GetActorRefOwner GetFactionOwner IsActivationBlocked SetMotionType GetCurrentLocation",
    "Faction":"",
    "Game":"FindRandomActor FindClosestActor GetPlayer GetFormFromFile GetForm GetGameSettingFloat SetGameSettingFloat GetCameraState IsPluginInstalled IsMovementControlsEnabled IsVATSPlaybackActive ForceFirstPerson ForceThirdPerson UpdateThirdPerson FadeOutGame QuitToMainMenu ForceDisableSSRGodraysDirLight SetCharGenHUDMode",
    "Debug":"Notification MessageBox",
    "InputEnableLayer":"Create Delete EnableFighting EnableCamSwitch EnableActivate EnableZKey EnableVATS EnableFastTravel EnableFavorites EnableSneaking EnableMovement Reset",
    "Input":"GetMappedKey",
    "Math":"LogicalAnd Sin Cos Atan Asin Sqrt Pow Floor Abs",
    "Utility":"GetCurrentRealTime RandomInt Wait IsInMenuMode WaitMenuMode SetINIFloat CallGlobalFunctionNoWait",
    "UI":"IsMenuOpen IsMenuRegistered RegisterCustomMenu OpenMenu CloseMenu Load Invoke Get Set",
}
def compile_all(names=('ScrapRollRun',),source=S,output=OUT/"Scripts"):
    flags="Flag Hidden 0\nFlag Conditional 1\n"
    output.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="sroll-psc-") as td:
        dst=P(td)
        (dst/"flags.flg").write_text(flags,"utf8")
        a=BA2(DATA/"Fallout4 - Misc.ba2")
        try:
            for k,nameset in API.items():
                f=SE/(k+".pex")
                obj=Pex(f.read_bytes() if f.is_file() else a.get(f"Scripts/{k}.pex"))
                source_text=[f"Scriptname {k} "+(f"extends {obj.parent} " if obj.parent else "")+"Native"]
                if k=="UI":source_text.append("Struct MenuData\nInt menuFlags\nInt movieFlags\nInt extendedFlags\nInt depth\nEndStruct")
                if k=="Actor":source_text.append("Struct WornItem\nForm item\nForm model\nString modelName\nForm materialSwap\nTextureSet texture\nEndStruct")
                if k=="MQ101QuestScript":
                    if obj.parent!="Quest" or obj.properties.get("MQ101EnableLayer",("",))[0].lower()!="inputenablelayer":
                        raise RuntimeError("Unrecognized mirror controls")
                    source_text[0]="Scriptname MQ101QuestScript extends Quest"
                    source_text.append("InputEnableLayer Property MQ101EnableLayer Auto")
                for name in nameset.split():
                    key=next((x for x in obj.functions if x.lower()==name.lower()),None)
                    if not key:raise RuntimeError(f"Missing {k}.{name}")
                    ret,params,_,_=obj.functions[key]
                    args=", ".join(t.replace("#",":")+" "+n for n,t in params)
                    if key.startswith("On") and key[2].isupper():
                        source_text.append(f"Event {key}({args}) Native")
                    else:
                        pre=ret.replace("#",":")+" " if ret.lower()!="none" else ""
                        gl=" Global" if k in {"Game","Math","Utility","UI","Debug","Input","Weather"} or (k=="InputEnableLayer" and name=="Create") else ""
                        source_text.append(f"{pre}Function {key}({args}){gl} Native")
                (dst/(k+".psc")).write_text("\n".join(source_text)+"\n","utf8")
        finally:a.f.close()
        for path in [ROOT/"travel/ScrapRollRoutes.psc",ROOT/"travel/ScrapRollArcade.psc.in",*S.glob("*.psc")]:
            if not path.exists():continue
            name=path.name.split('.')[0]
            if name in names:continue
            rows=re.findall(r"(?mi)^[ \t]*(?:(?:[a-z0-9_]+(?:\[\])?)[ \t]+)?function\s+\w+\([^\r\n]*?\)\s*global\b",path.read_text("utf8"))
            if rows:
                (dst/(name+".psc")).write_text("Scriptname "+name+" Native Hidden\n"+"\n".join(l.strip()+" Native" for l in rows)+"\n","utf8")
        for name in names:
            orig=source/(name+".psc")
            if not orig.exists():orig=S/(name+".psc")
            shutil.copyfile(orig,dst/(name+".psc"))
        cmd=[str(CAP),"-g","fallout4","-r","--final","--enable-debug-info=0","-f","flags.flg","--async-read=0","--async-write=0"]
        for name in names:
            r=subprocess.run(cmd+[name+".psc"],cwd=dst,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
            if r.returncode or not (dst/(name+".pex")).is_file():raise RuntimeError(r.stdout.decode("utf8","replace"))
            data=(dst/(name+".pex")).read_bytes();p=Pex(data)
            assert p.name==name
            off=16+sum(2+len(x.encode()) for x in p.header)
            head=b''.join(struct.pack("<H",len(b))+b for b in [(name+".psc").encode(),b"Party1Noodle",b"ScrapRoll"])
            data=data[:8]+struct.pack("<Q",1798416000)+head+data[off:]
            assert Pex(data).functions==p.functions
            (output/(name+".pex")).write_bytes(data)
            print(name,len(data),len(p.functions),"functions",len(p.variables),"variables")
if __name__=="__main__":
    import sys
    compile_all(tuple(sys.argv[1:]) or ("ScrapRollRun",))
