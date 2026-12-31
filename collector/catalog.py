"""Build the collector's stock-game FormLists from local master headers.

Only master FormIDs are emitted. The two item lists form a positive inventory
filter as well as radius-search inputs. Blank/unknown forms are never eligible
by default. Placed reference ownership, locks, quest reservation, death and
current actor state must still be checked at contact time.

Papyrus API (hexadecimal local IDs)
    840 / 841   FindAllReferencesOfType and inventory HasForm allow-lists.
    842         Ordinary container bases, subject to per-reference guards.
    843 / 847   Enemy candidates by type / keyword. Never authorize by search.
    844         Known excluded inventory. Unknown forms still need positive ID.
    845 / 846   After IsDead, verify IsInFaction against 845 and actual actor
                base against 846. Check the resolved leveled base too. A dead
                actor's current combat hostility alone is unreliable.

Base records cannot reveal reference scripts, quest aliases or a player-built
copy of ordinary furniture. Check ownership, IsQuestItem, blocked activation,
workshop links and important actor status again before changing a reference.
"""
from __future__ import annotations

import os
from pathlib import Path
import re
import struct
import sys

# Support both the project-root build and an isolated collector build script.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    from extensions.catalog import entries, model_path, sources, walk
finally:
    del sys.path[0]


MASTERS = ("Fallout4.esm", "DLCRobot.esm", "DLCworkshop01.esm", "DLCCoast.esm",
           "DLCworkshop02.esm", "DLCworkshop03.esm", "DLCNukaWorld.esm")
DEFAULT_DATA = r"C:\Program Files (x86)\Steam\steamapps\common\Fallout 4\Data"
LISTS = {
    0x840: "SRC_GroundMisc",
    0x841: "SRC_GroundItems",
    0x842: "SRC_LootContainers",
    0x843: "SRC_EnemySearch",
    0x844: "SRC_ExcludedInventory",
    0x845: "SRC_EnemyFactions",
    0x846: "SRC_EnemyBases",
    0x847: "SRC_ActorTypes",
}
ITEMS = frozenset("MISC ALCH INGR AMMO ARMO WEAP BOOK NOTE KEYM".split())
TYPES = ITEMS | {"KYWD", "FACT", "CONT", "NPC_", "LVLN"}

# Exact EDIDs. A faction match alone cannot establish corpse eligibility.
FACTIONS = frozenset("""
    RaiderFaction GunnerFaction SuperMutantFaction FeralGhoulFaction
    MutantHoundFaction ViciousDogFaction MoleRatFaction RadroachFaction
    BloodbugFaction BloatflyFaction StingwingFaction MirelurkFaction
    YaoGuaiFaction RadScorpionFaction DeathclawFaction TriggermanFaction
    DLC01RaiderFaction DLC03AnglerFaction DLC03FogCrawler DLC03_GulperFaction
    DLC03_WolfFaction DLC03TrapperFaction DLC03TrapperFactionWoods
    DLC03TrapperFactionCoast DLC04HostileGhoulFaction DLC04RadAntFaction
""".split())
ACTOR_TYPES = frozenset("ActorType" + name for name in """
    NPC Creature Animal Human Molerat Bug Mirelurk FeralDog Deathclaw
    FeralGhoul SuperMutant ViciousDogPack YaoGuai RadScorpion Gulper
""".split())
UNSAFE_KEYWORDS = frozenset("""
    DummyObject FeaturedItem BobbleheadKeyword WorkshopContainerKeyword
    ActorTypeChild ActorTypeDogmeat ActorTypeLibertyPrime
""".split())
ENEMY = re.compile(
    r"(?:Enc|Lvl|LChar)(?:Raider|Gunner|Triggerman|Radroach|Molerat|FeralGhoul|"
    r"ViciousDog|SuperMutant|MutantHound|Mirelurk|Stingwing|Bloatfly|Bloodbug|"
    r"YaoGuai|Deathclaw|RadScorpion|Angler|Gulper|FogCrawler|HermitCrab|"
    r"Trapper|Wolf|CaveCricket|Gatorclaw|RadRat|RadAnt|Bloodworm|Nukalurk)", re.I)
SPECIAL_ACTOR = re.compile(
    r"face|template|voice|child|companion|tamed|friendly|petdog|workshop|"
    r"legendary|powerarmor|boss|special|queen|behemoth|suicid|bomb|robot|"
    r"turret|guard|prisoner|captive|nonhostile|fake|deadbody|unaggressive|"
    r"noaggro|radiant|disciple|operator|raider\d+pack|_sabot|spokeman|spokesman", re.I)
# Essential, character preset, unique, protected, summonable, ghost, invulnerable.
SPECIAL_ACBS = 0x2 | 0x4 | 0x20 | 0x800 | 0x4000 | 0x20000000 | 0x80000000
SPECIAL = re.compile(
    r"^(?:DN|MS\d|MQ|BoS|Inst[MR\d]|MinRecruit|Min\d|RR[MR\d]|FF|COMMacCready|"
    r"V118|ADV\d|FarHarbor|QA|AAA_|HC_Sippable|OLD|GZVaultTec|VRWorkshop|"
    r"VRComponent|ChargeCard|FlightDataRecorder|TanneryHidesBundle|FogCondensor|"
    r"NukaCade_BasketBall)|(?:DN|MS|MQ)\d+|AcadiaM\d+|CharGen|PlayerHouse|Jezebel|"
    r"debug|test|dummy|quest|unique|unqiue|do_?not_?place|dontplace|noactivate|"
    r"obsolete|nonplayable|script_only|interface_only|vendor|workshop|holding|"
    r"alias|copy\d|duplicate\d|keycard|password|holotape|schematic|pipboy", re.I)
CONTAINER = re.compile(
    r"Loot_|Office(?:FileCabinet|Desk)|Prewar_|Vault111(?:Office|_LootLocker|_Ruin_)|"
    r"Vault_(?:Locker|Dresser|Desk)|CigaretteMachine|MilkVendingMachine|"
    r"Federalist(?:Dresser|FileCabinet|Desk)|LunchPail|WoodCrate|ModernDomestic|"
    r"MetalBox|IceMachine|HighTech(?:Cubicle|TrashCan|Desk|FilingCabinet)|"
    r"TrashBin|Trashcan|FootLocker|CashRegisterContainer|ACUnit|HollowedOutRockChest|"
    r"MeatBag|Institute(?:TrashCan|Medkit|Cabinet|_Locker)|TentContainer", re.I)
ORDINARY_MISC = re.compile(
    r"Caps001|BobbyPin|StingwingBarb|SubwayTicket|NapkinClean|FolderPapers0[12]|"
    r"(?:Book|Magazine|Comic)Burnt0\d|LunchBoxKids01|BotModel(?:Parts0\d|Gutsy|"
    r"Handy|Protectron|Eyebot|Sentry)", re.I)
ARMOR = re.compile(
    r"Armor_(?:Army|Batting|BoS|Combat|DCGuard|Disciples|FlightHelmet|Gasmask|"
    r"Gunner|HardHat|HazmatSuit|Highschool|Leather|Marine|Metal|MiningHelmet|"
    r"Operators|Pack|Raider|Railroad0|Robot|Rustic|Synth|Trapper|Wastelander|Western)|"
    r"SuperMutant(?:Armor|Rags|Helmet)|Clothes_?(?:Baseball|Bathrobe|BlackRim|"
    r"Bowler|Chef|Coastguard|Courser|Dog_|EyeGlasses|FancyGlasses|Fatigues|"
    r"Fisherman|Generic|GrayKnit|Greaser|Longshoreman|Military|Minuteman|"
    r"Mobster|Pastor|PirateHat|Police|Postman|PreWar|Resident|RoundSun|Sequin|"
    r"Slinky|Suit|Summer|SunGlasses|Tattered|Tuxedo|Visor|Wasteland|Wig|WinterHat)", re.I)
SPECIAL_EQUIPMENT = re.compile(
    r"teleport|vertibird|artillery|homing|beacon|fake|trapflame|fatmanbomb|"
    r"mechanist|luckyRabbit|intimidate|scentgrenade|frenzy|alienblasterturret|"
    r"mirelurkspawn|fusioncore|wedding|tesla|reward|prototype|disguise", re.I)


def _loot_script(vmad: bytes) -> bool:
    """Stock ammo boxes/medkits often only have this lock-based extra loot script."""
    return (len(vmad) >= 8 and struct.unpack_from("<HH", vmad, 4) == (1, 19)
            and vmad[8:27].lower() == b"lockextralootscript")


def _item(sig: str, name: str, fields: dict[bytes, bytes], keywords: set[str]) -> bool:
    if sig == "MISC":
        return (b"CVPA" in fields or "ObjectTypeLooseMod" in keywords
                or bool(ORDINARY_MISC.fullmatch(name)))
    if sig in ("ALCH", "INGR"):
        return not re.search(r"Serum|Birthday|Healthpak|DogWhistle|^CoA_|^BrainGround|V81", name, re.I)
    if SPECIAL_EQUIPMENT.search(name):
        return False
    if sig == "AMMO":
        return name.lower().startswith("ammo")
    if sig == "WEAP":
        return "ObjectTypeWeapon" in keywords
    if sig == "ARMO":
        return bool(ARMOR.match(name))
    # Exclude keys, holotapes, notes, books and magazines, including unread ones.
    return False


def _records(data: Path):
    """Resolve both header IDs and KWDA via each source's own MAST slots."""
    rank = {name.casefold(): index for index, name in enumerate(MASTERS)}
    records = {}
    for source in sources(data, MASTERS):
        slots = tuple(rank[n.casefold()] << 24 for n in (*source.masters, source.name))
        for sig, raw_id, flags, body in walk(source, TYPES, TYPES):
            fid = slots[raw_id >> 24] | (raw_id & 0xFFFFFF)
            if flags & 0x20:  # a deleted override must not resurrect the master
                records.pop(fid, None)
                continue
            fields = dict(entries(body))
            edid = fields.get(b"EDID", b"").split(b"\0", 1)[0].decode("ascii", "replace")
            keys = tuple(slots[k >> 24] | (k & 0xFFFFFF)
                         for k, in struct.iter_unpack("<I", fields.get(b"KWDA", b"")))
            records[fid] = (sig, flags, edid, keys, fields)
    return records


def collect(data: Path) -> dict[int, set[int]]:
    records = _records(data)
    out = {n: set() for n in LISTS}
    kw = {i: r[2] for i, r in records.items() if r[0] == "KYWD"}
    for fid, (sig, flags, edid, keys, fields) in records.items():
        if sig in ITEMS:
            out[0x844].add(fid)
        if not edid or flags & 0x800:  # initially disabled
            continue
        if sig == "FACT":
            if edid in FACTIONS:
                out[0x845].add(fid)
            continue
        if sig == "KYWD":
            if edid in ACTOR_TYPES:
                out[0x847].add(fid)
            continue
        name = re.sub(r"^DLC0[1-6]_?", "", edid, flags=re.I)
        if SPECIAL.search(name) or b"XOWN" in fields:
            continue
        if b"VMAD" in fields and (sig != "CONT" or not _loot_script(fields[b"VMAD"])):
            continue
        keywords = {kw.get(k, "") for k in keys}
        if keywords & UNSAFE_KEYWORDS:
            continue
        if sig in ("NPC_", "LVLN"):
            # Workshop cage inhabitants can be tamed even with an Enc* base.
            if edid.upper().startswith("DLC02") or not ENEMY.match(name) or SPECIAL_ACTOR.search(name):
                continue
            if sig == "NPC_":
                acbs = fields.get(b"ACBS", b"")
                if len(acbs) < 4 or struct.unpack_from("<I", acbs)[0] & SPECIAL_ACBS:
                    continue
                out[0x846].add(fid)
            out[0x843].add(fid)
            continue
        if flags & 4 or not fields.get(b"FULL", b"").strip(b"\0"):
            continue
        model_tags = (b"MOD2", b"MOD4") if sig == "ARMO" else (b"MODL",)
        if not any(model_path(fields.get(k, b"")) for k in model_tags):
            continue
        if sig == "CONT":
            if CONTAINER.match(name):
                out[0x842].add(fid)
        elif _item(sig, name, fields, keywords):
            out[0x840 if sig == "MISC" else 0x841].add(fid)
            out[0x844].remove(fid)
    return out


def make() -> list[tuple[str, int, bytes, int]]:
    """Return new FLST bodies. The caller writes the ESP's own header slot."""
    selected = collect(Path(os.environ.get("FALLOUT4_DATA", DEFAULT_DATA)))
    result = []
    for local, name in LISTS.items():
        if not selected[local]:
            raise ValueError(f"Unexpected empty collector list {name}")
        editor_id = name.encode("ascii") + b"\0"
        header = struct.pack("<4sH", b"EDID", len(editor_id)) + editor_id
        links = b"".join(struct.pack("<4sHI", b"LNAM", 4, i) for i in sorted(selected[local]))
        result.append(("FLST", local, header + links, 0))
    return result
