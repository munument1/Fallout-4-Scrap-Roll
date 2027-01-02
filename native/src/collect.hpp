// SPDX-License-Identifier: GPL-3.0-only
// What the ball picks up. This file decides and shows, the script SRCCollector moves the thing itself into the hold,
// a container of our own that the game saves. So nothing that was collected depends on this plugin.
#pragma once
#include "layer.hpp"
#include <chrono>
#include <deque>
#include <functional>
#include <map>
#include <unordered_map>
#include <unordered_set>

namespace src {
constexpr auto script = "SRCCollector";

template <class... Args> bool callScript(const char* function, Args... args) {
    auto* game = RE::GameVM::GetSingleton();
    auto  vm = game ? game->GetVM() : nullptr;
    return vm && vm->DispatchStaticCall(script, function, RE::BSTSmartPointer<RE::BSScript::IStackCallbackFunctor>{}, args...);
}

// What a trader would pay for something of this value: the game's own sum of charisma, perks and the upper limit. The number is
// the same for 1.10.984 and 1.11.240. Where the code there looks different, as in 1.10.163, the base game's sum is done here
// and only the perks are missing.
inline float price(float value, RE::Actor* trader) {
    auto* p = RE::PlayerCharacter::GetSingleton();
    auto* values = RE::ActorValue::GetSingleton();
    const float charisma = p && values && values->charisma ? p->GetActorValue(*values->charisma) : 1;
    using Price = float (*)(float, float, bool, RE::TESObjectREFR*);
    static const Price game = []() -> Price {
        if (REX::FModule::GetRuntimeIndex() == REX::FModule::Runtime::kOG) return nullptr;
        // push rbx | sub rsp,50h | movaps [rsp+40h],xmm6 | movzx ebx,r8b
        constexpr std::uint8_t start[]{0x40, 0x53, 0x48, 0x83, 0xEC, 0x50, 0x0F, 0x29, 0x74, 0x24, 0x40, 0x41, 0x0F, 0xB6, 0xD8};
        const auto* code = reinterpret_cast<const std::uint8_t*>(REL::ID(2208969).address());
        if (std::equal(std::begin(start), std::end(start), code)) return reinterpret_cast<Price>(reinterpret_cast<std::uintptr_t>(code));
        REX::WARN("the game's price function was not found");
        return nullptr;
    }();
    if (game && trader) return game(value, charisma, true, trader);
    return value*std::clamp(1/(3.5f - 1.5f*charisma*.1f), 0.f, .8f);
}

struct Collector {
    using Ref = RE::NiPointer<RE::TESObjectREFR>;
    static constexpr int perFrame = 4;

    RE::TESObjectREFR* hold{};
    RE::TESGlobal*     reply{};
    RE::Actor*         trader{};
    RE::BGSKeyword    *settlement{}, *workshopItem{}, *featured{};
    std::unordered_set<std::uint32_t>        listed;        // base game things on our own lists
    std::unordered_set<std::uint32_t>        boxes;         // kinds of containers with loot
    // What the workshop can scrap, and into what. Read from the game's own recipes, so DLC and other mods are in it.
    struct Scrap { std::vector<std::pair<RE::TESObjectMISC*, std::int32_t>> parts; bool car{}, tree{}; };
    std::unordered_map<std::uint32_t, Scrap> scraps;
    // Switches of the settings menu, globals in the plugin from 0x8A0 on. All of them work without the menu as well.
    enum Switch { kJunk, kAid, kGear, kPaper, kPersonal, kOthers, kBoxes, kBoxesLocked, kBodies, kLiving, kLoose, kCars, kTidy, kTrees, kMusic, kSwitches };
    std::array<RE::TESGlobal*, kSwitches>    switches{};
    bool on(Switch s) const { return switches[s] ? switches[s]->value != 0 : s != kPaper && s != kOthers && s != kBoxesLocked && s != kTrees; }
    std::vector<Ref>                         near;
    std::unordered_map<std::uint32_t, float> asked;         // given to the script, seconds ago
    std::vector<RE::NiPointer<RE::NiAVObject>> pieces;       // everything in the hold is seen on the ball, nothing is left out
    Layer layer;
    float widest{};
    Vec   latest{};                                         // where on the ball the last piece went
    struct Model { RE::NiPointer<RE::NiNode> node; float size; };
    std::unordered_map<std::string, Model> models;          // kept only while the ball is being covered
    std::deque<std::string>                  waiting;       // models still to be put on the ball after loading
    float scan{}, sound{}, asking{-1};
    bool  dressed{}, choosing{};           // the question is open, nothing is picked up
    bool  onward{};                        // the last answer was to keep rolling
    struct Doubt { std::uint32_t id; RE::NiPointer<RE::NiAVObject> piece; float age; };
    struct Leaving { std::uint32_t id; RE::TESBoundObject* kind; float age; };
#ifdef SRC_DIAGNOSTICS
    std::unordered_map<std::uint32_t, std::chrono::steady_clock::time_point> touched;      // when the ball first met a thing, for the tests
    long long since(std::uint32_t id) { return std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now() - touched[id]).count(); }
#endif
    std::vector<Leaving> leaving;                           // scenery the script was asked to take away
    // The hold gets the scrap at once, as real things in the save. What it was before is only a look: kept in F4SE's part of the
    // save and shown on the ball in place of that scrap. Without that part the scrap itself is shown.
    std::vector<std::uint32_t> looks;
    RE::TESGlobal* ours{};                                  // the player stands in a settlement of his own, says the script
    float          looked{9};
    std::vector<Doubt> doubts;                              // shown on the ball, not yet known to be in the hold
    // A box stays where it is, only what lies in it comes to the ball. One at a time, and nothing else meanwhile, so that what is
    // new in the hold came out of it.
    struct {
        std::uint32_t id{};
        float age{};
        bool  done{};
        std::unordered_map<RE::TESBoundObject*, std::uint32_t> before;
    } box;
    // The dead. The script moves them into our room and keeps the list of them in the save. On the ball is a copy of each as it lay
    // there, which is kept while the game runs. After a load they are fetched one by one, far below the floor, to copy them again.
    // off: from where the game has it to the middle of its bones. low: how far its lowest bone is under that.
    struct Body { RE::NiPointer<RE::NiAVObject> copy; Vec side; float size; Vec off; float low; };
    RE::BGSListForm* bodies{};
    RE::BGSKeyword*  turret{};
    RE::BGSKeyword  *plate{}, *child{}, *people[4]{};         // power armor pieces, children, who can be robbed alive
    std::unordered_map<std::uint32_t, Body> carried;
    std::unordered_set<std::uint32_t>       stripped;       // robbed alive just now
    std::unordered_map<std::uint32_t, float> dropped;       // put down by the player, seconds ago. Left alone until the ball has been away from them
    std::deque<std::uint32_t>               fetching;
    struct Fetch { std::uint32_t id; float age; float seen; };
    std::unordered_map<std::uint32_t, int>  missed;         // did not show up in time, try again
    std::vector<Fetch>                      coming;         // a few at a time
    struct Fall { std::uint32_t id; Vec to; std::vector<std::int32_t> loot; };
    std::deque<Fall>                        falling;
    float pouring{};
    bool  arrived{};                                        // the first look around after a load
    int   placed{}, emptied{}, robbed{};
    enum Why { kTaken, kGone, kKind, kUnlisted, kQuest, kOwned, kSettlement, kWall, kLocked, kStorage, kPocket, kWhys };
    int   taken{}, kept{}, refused[kWhys]{};                            // why things near the ball were left alone, for the tests
    std::uint32_t last{};

    void ready(RE::TESDataHandler* data, const char* plugin) {
        hold = nullptr;
        if (auto* f = data->LookupForm(0x815, plugin); f && f->IsReference()) hold = static_cast<RE::TESObjectREFR*>(f);
        reply = nullptr;
        if (auto* f = data->LookupForm(0x817, plugin); f) reply = f->As<RE::TESGlobal>();
        settlement = RE::TESForm::GetFormByID<RE::BGSKeyword>(0x83C9A);
        workshopItem = RE::TESForm::GetFormByID<RE::BGSKeyword>(0x54BA6);
        featured = RE::TESForm::GetFormByID<RE::BGSKeyword>(0x1B3FAC);
        bodies = nullptr;
        if (auto* f = data->LookupForm(0x848, plugin); f) bodies = f->As<RE::BGSListForm>();
        turret = RE::TESForm::GetFormByID<RE::BGSKeyword>(0xB2BF3);
        plate = RE::TESForm::GetFormByID<RE::BGSKeyword>(0x4D8A1);
        child = RE::TESForm::GetFormByID<RE::BGSKeyword>(0x1157E8);
        for (int i = 0; const auto id : {0x2CB72u, 0xEAFB7u, 0x10C3CEu, 0x6D7B6u}) people[i++] = RE::TESForm::GetFormByID<RE::BGSKeyword>(id);      // humans, ghouls, synths, super mutants
        for (int i = 0; i < kSwitches; ++i) {
            auto* f = data->LookupForm(0x8A0 + i, plugin);
            switches[i] = f ? f->As<RE::TESGlobal>() : nullptr;
        }
        ours = nullptr;
        if (auto* f = data->LookupForm(0x8AF, plugin); f) ours = f->As<RE::TESGlobal>();
        recipes(data);
        listed.clear();
        for (const auto id : {0x840u, 0x841u})
            if (auto* f = data->LookupForm(id, plugin); f)
                if (auto* l = f->As<RE::BGSListForm>())
                    for (auto* e : l->arrayOfForms) if (e) listed.insert(e->GetFormID());
        boxes.clear();
        if (auto* f = data->LookupForm(0x842, plugin); f)
            if (auto* l = f->As<RE::BGSListForm>())
                for (auto* e : l->arrayOfForms) if (e) boxes.insert(e->GetFormID());
    }
    void clearPieces() {
        for (auto& p : pieces) if (p->parent) p->parent->DetachChild(p.get());
        pieces.clear();
        waiting.clear();
        fetching.clear();
        coming.clear();
        models.clear();
        layer = {};
        widest = 0;
        missed.clear();
        placed = 0;
    }
    void reset() {          // another game was loaded
        clearPieces();
        near.clear();
        asked.clear();
        doubts.clear();
        leaving.clear();
        looked = 9;
        carried.clear();
        dropped.clear();
        stripped.clear();
        falling.clear();
        arrived = false;
        box = {};
        dressed = choosing = false;
        asking = -1;
        scan = sound = 0;
    }

    static bool within(const char* path, std::string_view what) {
        const std::string_view all{path ? path : ""};
        return std::search(all.begin(), all.end(), what.begin(), what.end(), [](char a, char b) { return std::tolower(static_cast<unsigned char>(a)) == b; }) != all.end();
    }
    void recipes(RE::TESDataHandler* data) {
        scraps.clear();
        auto* filter = RE::TESForm::GetFormByID<RE::BGSKeyword>(0x106D8F);
        if (!filter) return;
        using T = RE::ENUM_FORM_ID;
        for (auto* c : data->GetFormArray<RE::BGSConstructibleObject>()) {
            if (!c || !c->createdItem || !c->requiredItems || !c->filterKeywords.HasKeyword(filter)) continue;
            Scrap all;
            for (const auto& [form, n] : *c->requiredItems) {
                auto* part = form ? form->As<RE::BGSComponent>() : nullptr;
                auto* item = part ? part->scrapItem : form ? form->As<RE::TESObjectMISC>() : nullptr;
                if (item && n.i && n.i < 1000) all.parts.emplace_back(item, static_cast<std::int32_t>(n.i));
            }
            const auto add = [&](RE::TESForm* f) {
                if (!f || all.parts.empty() || (f->GetFormType() != T::kMSTT && f->GetFormType() != T::kSTAT && f->GetFormType() != T::kSCOL)) return;
                Scrap one = all;
                const auto look = [&](RE::TESBoundObject* o) {
                    const char* path = o ? model(o) : nullptr;
                    one.car |= within(path, "vehicles");
                    one.tree |= within(path, "landscape") || within(path, "trees");
                };
                look(f->As<RE::TESBoundObject>());
                if (auto* many = f->As<RE::BGSStaticCollection>(); many && many->dataMap) for (auto& [o, where] : *many->dataMap) look(o);
                scraps.emplace(f->GetFormID(), std::move(one));
            };
            if (auto* list = c->createdItem->As<RE::BGSListForm>()) for (auto* f : list->arrayOfForms) add(f);
            else add(c->createdItem);
        }
    }
    // Quest things and what the game shows large go straight into the player's pocket (kPocket), so they can never be launched.
    // Anything not plainly allowed stays where it is.
    Why judge(RE::TESObjectREFR* r) {
        if (!r || r->IsDeleted() || r->IsDisabled() || !r->Get3D()) return kGone;
        if (auto* who = r->As<RE::Actor>()) return who->IsDead(true) ? judgeBody(who) : judgeLiving(who);
        auto* base = r->GetObjectReference();
        using T = RE::ENUM_FORM_ID;
        if (!base) return kKind;
        const auto type = base->GetFormType();
        if (type == T::kMSTT || type == T::kSTAT || type == T::kSCOL) return judgeScenery(r, base, type == T::kMSTT);
        if (!base->GetPlayable(nullptr)) return kKind;
        if (type == T::kCONT) return judgeBox(r, base);
        const bool paper = type == T::kBOOK || type == T::kNOTE || type == T::kKEYM;
        if (!paper && type != T::kMISC && type != T::kALCH && type != T::kINGR && type != T::kAMMO && type != T::kWEAP && type != T::kARMO) return kKind;
        const bool personal = quest(r->extraList.get()) || shown(base);
        if (personal) {
            if (!on(kPersonal)) return kQuest;
        } else if (!on(paper ? kPaper : type == T::kMISC ? kJunk : type == T::kWEAP || type == T::kARMO ? kGear : kAid)) return kKind;
        // The lists cover the base game and its DLC. Things of other mods go by their kind, loose ones only if they are scrap.
        const auto id = base->GetFormID();
        if (paper || personal) {
        } else if ((id >> 24) < 7) {
            if (!listed.contains(id)) return kUnlisted;
        } else if (type == T::kMISC) {
            auto* m = base->As<RE::TESObjectMISC>();
            if (!m || !m->componentData || m->componentData->empty()) return kUnlisted;
        }
        if (owned(r) && (personal || !on(kOthers))) return kOwned;
        if (workshopItem && r->GetLinkedRef(workshopItem)) return kSettlement;
        // In a settlement, things made while playing are what the player built or laid down there.
        if ((r->GetFormID() >> 24) == 0xFF && home(r)) return kSettlement;
        return personal ? kPocket : kTaken;
    }

    // Somebody's own, even where taking it would not count as stealing. Loot in a place that merely belongs to raiders is free.
    static bool owned(RE::TESObjectREFR* r) {
        if (r->IsCrimeToActivate()) return true;
        auto* x = r->extraList.get();
        const auto* owner = x && x->HasType(RE::EXTRA_DATA_TYPE::kOwnership) ? r->GetOwner() : nullptr;
        return owner && owner->GetFormID() != 0x7 && owner->GetFormID() != 0x1C21C;       // the player, the player's faction
    }
    // Cones, carts, cars and the like anywhere. What stands still only in a settlement of the player's own, which the script checks.
    // Scenery that was combined with other scenery has no shape of its own and never gets here.
    Why judgeScenery(RE::TESObjectREFR* r, RE::TESBoundObject* base, bool loose) {
        const auto known = scraps.find(base->GetFormID());
        if (known == scraps.end()) return kUnlisted;
        const auto& s = known->second;
        if ((r->IsCreated() && !stage) || (workshopItem && r->GetLinkedRef(workshopItem))) return kSettlement;       // built or moved by the player
        const bool there = home(r);
        if ((there && !(ours && ours->value)) || (!loose && !there) || (there && !on(kTidy)) || (!there && !on(s.car ? kCars : kLoose)) || (s.car && !on(kCars)) || (s.tree && !on(kTrees))) return kKind;
        auto* x = r->extraList.get();
        if (quest(x)) return kQuest;
        if (x && x->HasType(RE::EXTRA_DATA_TYPE::kPowerLinks)) return kSettlement;
        if (owned(r) && !on(kOthers)) return kOwned;
        return r->Get3D()->worldBound.fRadius <= (loose ? 460 : 320) ? kTaken : kUnlisted;              // not a whole house
    }
#ifdef SRC_DIAGNOSTICS
    static inline bool stage{};             // while filming, what the film put into the street counts as having lain there
#else
    static constexpr bool stage = false;
#endif
    bool home(RE::TESObjectREFR* r) const {
        if (stage) return false;
        auto* place = r->GetCurrentLocation();
        return place && settlement && place->HasKeyword(settlement);
    }
    // How far the thing is from there, by the box around it. The sphere around a car is much wider than the car.
    static Vec nearest(RE::TESObjectREFR* r, RE::NiAVObject* shape, Vec to) {
        const auto& b = r->GetObjectReference()->boundData;
        const auto& w = shape->world;
        const Vec   d = to - Vec{w.translate.x, w.translate.y, w.translate.z};
        const float low[]{float(b.boundMin.x), float(b.boundMin.y), float(b.boundMin.z)}, high[]{float(b.boundMax.x), float(b.boundMax.y), float(b.boundMax.z)};
        Vec at{w.translate.x, w.translate.y, w.translate.z};
        for (int i = 0; i < 3; ++i) {
            const Vec axis{w.rotate[i][0], w.rotate[i][1], w.rotate[i][2]};
            at = at + axis*std::clamp(d.dot(axis), std::min(low[i], high[i])*w.scale, std::max(low[i], high[i])*w.scale);
        }
        return at;
    }
    // Much bigger things are shown smaller, or nothing but them would be on the screen.
    static float shrink(float size, float most) { return size > most ? std::pow(size/most, -.85f) : 1; }

    static bool quest(const RE::ExtraDataList* x) {
        return x && (x->HasType(RE::EXTRA_DATA_TYPE::kAliasInstanceArray) || x->HasType(RE::EXTRA_DATA_TYPE::kFromAlias));
    }
    // What the game shows large when the player gets it: things for quests, bobbleheads, magazines. He takes those himself.
    bool shown(RE::TESBoundObject* thing) const {
        const auto* all = featured && thing ? RE::fallout_cast<const RE::BGSKeywordForm*>(thing) : nullptr;
        return all && all->HasKeyword(featured, nullptr);
    }
    static bool questIn(RE::TESObjectREFR* r) {
        auto* list = r->inventoryList;
        if (!list) return false;
        const RE::BSAutoReadLock lock{list->rwLock};
        for (auto& item : list->data)
            for (auto* s = item.stackData.get(); s; s = s->nextStack.get())
                if (quest(s->extra.get())) return true;
        return false;
    }
    std::vector<std::uint32_t> load() const {
        std::vector<std::uint32_t> all;
        if (!bodies) return all;
        for (auto* f : bodies->arrayOfForms) if (f) all.push_back(f->GetFormID());
        if (bodies->scriptAddedTempForms) for (const auto id : *bodies->scriptAddedTempForms) all.push_back(id);
        std::erase_if(all, [&](auto id) { return dropped.contains(id); });
        return all;
    }
    // The game sorts its races into small, medium, large and very large. Goods of this value are what a body counts as.
    static float bodyValue(RE::Actor* a) {
        constexpr float value[]{15, 50, 150, 500};
        return a && a->race ? value[std::clamp(static_cast<int>(a->race->data.raceSize), 0, 3)] : 0;
    }
    // The dead of no name, big ones too. Somebody a quest may still ask for stays.
    // IsDead(true) leaves out those who are only down for a while, companions and settlers.
    Why judgeBody(RE::Actor* a) {
        if (!on(kBodies) || a->IsPlayerRef() || !a->IsDead(true) || !bodies || dropped.contains(a->GetFormID())) return kKind;
        const auto* npc = a->GetNPC();
        if (!npc || npc->IsEssential() || npc->IsUnique() || !a->race || a->race->GetFormID() == 0xD77E3) return kUnlisted;     // a vertibird has people in it
        if (child && a->HasKeyword(child)) return kUnlisted;
        if (ash(a))
            if (const auto pile = pileOf(a); !pile || !pile->Get3D() || pile->IsDisabled()) return kKind;
        if (quest(a->extraList.get()) || (!on(kPersonal) && personalIn(a))) return kQuest;       // launched, they would be lost with the body
        if (turret && a->HasKeyword(turret) && workshopItem && a->GetLinkedRef(workshopItem)) return kSettlement;     // the player can repair his own
        return kTaken;
    }
    // Dead turrets, and who was burnt to ashes: the game hides the body and lays down a pile for it. The pile goes to the ball then.
    static const RE::BSExtraData* ash(RE::Actor* a) {
        auto* x = a->extraList.get();
        return x ? x->GetByType(RE::EXTRA_DATA_TYPE::kAshpileRef) : nullptr;
    }
#ifdef SRC_DIAGNOSTICS
    static std::string tellPile(RE::Actor* a) {
        const auto* x = ash(a);
        if (!x) return "none";
        const auto* raw = reinterpret_cast<const std::uint32_t*>(reinterpret_cast<const char*>(x) + sizeof(RE::BSExtraData));
        const auto  it = reinterpret_cast<const RE::ObjectRefHandle*>(raw)->get();
        auto*       r = it.get();
        return std::format("{:X} {:X} ref {:08X} base {:08X} type {} shape {}", raw[0], raw[1], r ? r->GetFormID() : 0, r && r->GetObjectReference() ? r->GetObjectReference()->GetFormID() : 0,
            r && r->GetObjectReference() ? static_cast<int>(r->GetObjectReference()->GetFormType()) : -1, r && r->Get3D() != nullptr);
    }
#endif
    static Ref pileOf(RE::Actor* a) {
        const auto* x = ash(a);
        if (!x) return nullptr;
        const auto pile = reinterpret_cast<const RE::ObjectRefHandle*>(reinterpret_cast<const char*>(x) + sizeof(RE::BSExtraData))->get();
        return pile && pile.get() != a && !pile->As<RE::Actor>() ? pile : nullptr;
    }
    // Enemies of the player who carry and wear things. They live on with what the ball leaves them.
    Why judgeLiving(RE::Actor* a) {
        auto* p = RE::PlayerCharacter::GetSingleton();
        if (!on(kLiving) || a->IsPlayerRef() || !a->race || !std::ranges::any_of(people, [&](auto* k) { return k && a->HasKeyword(k); }) || (child && a->HasKeyword(child))) return kKind;
        const auto* npc = a->GetNPC();
        if (!npc || npc->IsEssential() || npc->IsUnique()) return kUnlisted;
        if (!a->GetHostileToActor(p)) return kOwned;
        if (questIn(a)) return kQuest;
        return loot(a).empty() ? kGone : kTaken;
    }
    // Only boxes the game fills again. What does not fill again is where players put their own things.
    Why judgeBox(RE::TESObjectREFR* r, RE::TESBoundObject* base) {
        const auto id = base->GetFormID();
        if (!on(kBoxes)) return kKind;
        if (!boxes.contains(id)) return kUnlisted;
        const bool gore = id >= 0x245AA5 && id <= 0x245AA8;             // the meat bags of the super mutants
        if (!gore && !(static_cast<int>(base->As<RE::TESObjectCONT>()->data.contFlags) & 2)) return kStorage;
        if (const auto* lock = r->GetLock(); lock && (static_cast<int>(lock->flags) & 1) && !on(kBoxesLocked)) return kLocked;
        if (quest(r->extraList.get())) return kQuest;
        if (!on(kPersonal) && questIn(r)) return kQuest;
        const auto* owner = r->GetOwner();
        if (r->IsCrimeToActivate() || (owner && owner->GetFormID() != 0x7 && owner->GetFormID() != 0x1C21C)) if (!on(kOthers)) return kOwned;
        if ((workshopItem && r->GetLinkedRef(workshopItem)) || home(r)) return kSettlement;
        return kTaken;
    }
    std::unordered_map<RE::TESBoundObject*, std::uint32_t> contents() const {
        std::unordered_map<RE::TESBoundObject*, std::uint32_t> all;
        if (auto* list = hold ? hold->inventoryList : nullptr) {
            const RE::BSAutoReadLock lock{list->rwLock};
            for (auto& item : list->data) all[item.object] += item.GetCount();
        }
        return all;
    }
    // The scrap that is shown as what it was. Looks without their scrap are forgotten.
    std::unordered_map<RE::TESBoundObject*, std::uint32_t> hidden() {
        std::unordered_map<RE::TESBoundObject*, std::uint32_t> all;
        const auto there = contents();
        std::erase_if(looks, [&](std::uint32_t id) {
            const auto known = scraps.find(id);
            if (known == scraps.end()) return true;
            for (const auto& [part, n] : known->second.parts) {
                const auto has = there.find(part);
                if (has == there.end() || has->second < all[part] + static_cast<std::uint32_t>(n)) return true;
            }
            for (const auto& [part, n] : known->second.parts) all[part] += static_cast<std::uint32_t>(n);
            return false;
        });
        return all;
    }
    static const char* model(RE::TESBoundObject* thing) {
        const auto* m = RE::fallout_cast<const RE::TESModel*>(thing);
        const char* path = m ? m->GetModel() : nullptr;
        return path && *path ? path : nullptr;
    }
    // One copy for every thing. Ammunition and caps come by the hundred and are shown as handfuls.
    static std::uint32_t copies(RE::TESBoundObject* thing, std::uint32_t n) {
        const bool many = thing->GetFormType() == RE::ENUM_FORM_ID::kAMMO || thing->GetFormID() == 0xF;
        return many ? (n + 11)/12 : n;
    }
    void unpack(RE::PlayerCharacter* p, float dt) {
        if (!box.id || (!box.done && (box.age += dt) < 2)) return;
        bool any = false;
        for (const auto& [thing, n] : contents()) {
            const auto old = box.before.find(thing);
            const auto more = n - std::min(n, old == box.before.end() ? 0u : old->second);
            if (!more) continue;
            if (!any) p->PlayPickUpSound(thing, true, false);
            any = true;
            taken += static_cast<int>(more);
            if (const char* path = model(thing))
                for (std::uint32_t i = 0; i < copies(thing, more); ++i) waiting.emplace_back(path);
        }
        emptied += any;
        box = {};
    }

    // Things that glow or flow have controllers, and the game can crash copying those. They are taken off for the moment of the copy.
    // Cloth on a copy is taken off. The ball hangs in the player's body, and after a change of region the game notes all cloth in there
    // as the player's, without holding on to it: when the ball was emptied, the next frame worked on cloth that was gone.
    static void stiffen(RE::NiAVObject* o) {
        if (!o) return;
        if (o->extra) {
            auto& all = o->extra->extra;
            for (auto i = all.begin(); i != all.end();)
                if (const auto* e = i->get(); e && e->GetRTTI() && std::string_view{e->GetRTTI()->GetName()} == "BSClothExtraData") i = all.erase(i);
                else ++i;
        }
        if (auto* n = o->IsNode()) for (auto& c : n->children) stiffen(c.get());
    }
    static RE::NiAVObject* copyOf(RE::NiAVObject* shape) {
        std::vector<std::pair<RE::NiObjectNET*, RE::NiPointer<RE::NiTimeController>>> off;
        const auto take = [&](RE::NiObjectNET* o) {
            if (!o || !o->controllers) return;
#ifdef SRC_DIAGNOSTICS
            REX::INFO("controller {} on {} {}", o->controllers->GetRTTI() ? o->controllers->GetRTTI()->GetName() : "?", o->GetRTTI() ? o->GetRTTI()->GetName() : "?", o->name.c_str());
#endif
            off.emplace_back(o, std::move(o->controllers));
            o->controllers = nullptr;
        };
        const auto walk = [&](const auto& self, RE::NiAVObject* o) -> void {
            take(o);
            if (auto* g = o->IsGeometry()) for (auto& p : g->properties) take(p.get());
            if (auto* n = o->IsNode()) for (auto& c : n->children) if (c) self(self, c.get());
        };
        walk(walk, shape);
        auto* copy = static_cast<RE::NiAVObject*>(shape->Clone());
        for (auto& [o, c] : off) o->controllers = c;
        stiffen(copy);
        return copy;
    }
    static void strip(RE::NiAVObject* o) {
        if (!o) return;
        o->collisionObject = nullptr;
        o->userData = 0;
        if (auto* fade = o->IsFadeNode()) {
            fade->currentFade = fade->currentDecalFade = fade->previousMaxA = 1;
            fade->flags.flags |= 1ull << 37;
        }
        if (auto* n = o->IsNode())
            for (auto& c : n->children) strip(c.get());
    }
    void add(RE::NiNode* ball, RE::NiAVObject* copy, Vec out, float size) {
        strip(copy);
        copy->SetAppCulled(false);
        ball->AttachChild(copy, true);
        pieces.emplace_back(copy);
        layer.add(out, size);
        widest = std::max(widest, size);
        latest = out;
    }
    static RE::NiTransform within(const RE::NiTransform& a, const RE::NiTransform& b) {
        RE::NiTransform out;
        const auto& r = b.rotate;
        const auto  along = [&](float x, float y, float z, int k) { return x*r[k][0] + y*r[k][1] + z*r[k][2]; };
        for (int i = 0; i < 3; ++i) for (int k = 0; k < 3; ++k) out.rotate[i][k] = along(a.rotate[i][0], a.rotate[i][1], a.rotate[i][2], k);
        const auto d = a.translate - b.translate;
        out.translate = {along(d.x, d.y, d.z, 0)/b.scale, along(d.x, d.y, d.z, 1)/b.scale, along(d.x, d.y, d.z, 2)/b.scale};
        out.scale = a.scale/b.scale;
        return out;
    }
    // Ragdolls move the bones in the world. The copy gets every bone where it is seen.
    static void freeze(RE::NiAVObject* from, RE::NiAVObject* to) {
        auto *a = from->IsNode(), *b = to->IsNode();
        if (!a || !b) return;
        for (auto& child : a->children) {
            if (!child) continue;
            for (auto& other : b->children) {
                if (!other || other->name != child->name) continue;
                other->local = within(child->world, from->world);
                freeze(child.get(), other.get());
                break;
            }
        }
    }
    // Where the bones of a body are, and the direction in which it is thinnest.
    struct Bones {
        std::vector<Vec> at;
        Vec middle, thin;
        bool in{};
        void gather(RE::NiAVObject* o) {
            auto* n = o->IsNode();
            if (!n) return;
            at.push_back({n->world.translate.x, n->world.translate.y, n->world.translate.z});
            for (auto& c : n->children) if (c) gather(c.get());
        }
        // The same from the places of the bones in each other. The game does not work out the world of a copy before it is drawn.
        void gather(RE::NiAVObject* o, Vec place, const std::array<Vec, 3>& axes, float scale, const RE::BSFixedString& from) {
            auto* n = o->IsNode();
            if (!n) return;
            const auto along = [&](Vec v) { return axes[0]*v.x + axes[1]*v.y + axes[2]*v.z; };
            const auto& l = o->local;
            place = place + along({l.translate.x, l.translate.y, l.translate.z})*scale;
            const std::array<Vec, 3> mine{along({l.rotate[0][0], l.rotate[0][1], l.rotate[0][2]}), along({l.rotate[1][0], l.rotate[1][1], l.rotate[1][2]}), along({l.rotate[2][0], l.rotate[2][1], l.rotate[2][2]})};
            const bool start = !in && n->name == from;
            if (start) at.clear(), in = true;
            at.push_back(place);
            const bool before = in;
            for (auto& c : n->children) if (c && !(done && !before)) gather(c.get(), place, mine, scale*l.scale, from);
            if (start) done = true;
        }
        bool done{};
        explicit Bones(RE::NiAVObject* body, bool copied = false) {
            static const RE::BSFixedString name{"COM"};
            auto* start = body->GetObjectByName(name);
            if (copied) gather(body, {}, {Vec{1, 0, 0}, Vec{0, 1, 0}, Vec{0, 0, 1}}, 1, name);
            else gather(start ? start : body);
            if (at.empty()) at.push_back({body->world.translate.x, body->world.translate.y, body->world.translate.z});
            for (const auto& p : at) middle = middle + p*(1.f/at.size());
            float m[3][3]{};
            for (const auto& p : at) {
                const Vec   d = p - middle;
                const float v[]{d.x, d.y, d.z};
                for (int i = 0; i < 3; ++i) for (int k = 0; k < 3; ++k) m[i][k] += v[i]*v[k];
            }
            // With the sum of the diagonal in front, the smallest axis becomes the one that grows fastest.
            const float all = m[0][0] + m[1][1] + m[2][2] + .001f;
            thin = {.13f, .17f, 1};
            for (int i = 0; i < 40; ++i)
                thin = unit({all*thin.x - Vec{m[0][0], m[0][1], m[0][2]}.dot(thin), all*thin.y - Vec{m[1][0], m[1][1], m[1][2]}.dot(thin), all*thin.z - Vec{m[2][0], m[2][1], m[2][2]}.dot(thin)});
        }
        Vec nearest(Vec to) const {
            return *std::ranges::min_element(at, {}, [&](const Vec& p) { return (p - to).len(); });
        }
    };
    // A copy of the thing as it lies there, turned with the ball from now on and sunk in a little.
    bool stick(RE::NiNode* ball, RE::NiAVObject* shape) {
        auto* copy = copyOf(shape);
        if (!copy) return false;
        const auto& b = ball->world;
        const auto& s = shape->world;
        const Vec   row[]{{b.rotate[0][0], b.rotate[0][1], b.rotate[0][2]}, {b.rotate[1][0], b.rotate[1][1], b.rotate[1][2]},
                          {b.rotate[2][0], b.rotate[2][1], b.rotate[2][2]}};
        const float shown = shrink(shape->worldBound.fRadius, 75), size = shape->worldBound.fRadius*shown;
        const Vec middle{shape->worldBound.center.x, shape->worldBound.center.y, shape->worldBound.center.z};
        const Vec centre{b.translate.x, b.translate.y, b.translate.z}, out = middle - centre;
        const Vec   way = unit(out), side{way.dot(row[0]), way.dot(row[1]), way.dot(row[2])};
        const float far = (Layer::radius + layer.height(side))*b.scale + size*.1f;
        const Vec at = (Vec{s.translate.x, s.translate.y, s.translate.z} - middle)*shown + way*far;
        for (int i = 0; i < 3; ++i) {
            const Vec axis{s.rotate[i][0], s.rotate[i][1], s.rotate[i][2]};
            for (int k = 0; k < 3; ++k) copy->local.rotate[i][k] = axis.dot(row[k]);
        }
        copy->local.translate = {at.dot(row[0])/b.scale, at.dot(row[1])/b.scale, at.dot(row[2])/b.scale};
        copy->local.scale = s.scale*shown/b.scale;
        add(ball, copy, side, size/b.scale);
        return true;
    }
    // Bodies stick to the ball with arms and legs spread, as stiff as in the game this is a bow to. The pose is the one the skeleton
    // of their race was made in.
    static void stretch(RE::NiAVObject* body, RE::NiAVObject* skeleton) {
        auto* n = skeleton->IsNode();
        if (!n) return;
        for (auto& bone : n->children) {
            if (!bone || !bone->IsNode()) continue;
            if (auto* own = bone->name.empty() ? nullptr : body->GetObjectByName(bone->name)) own->local = bone->local;
            stretch(body, bone.get());
        }
    }
    // Most bodies keep their bones in one long row, and only the bones something hangs on are nodes as well.
    static RE::BSFlattenedBoneTree* row(RE::NiAVObject* o) {
        if (!o) return nullptr;
        if (const auto* t = o->GetRTTI(); t && std::string_view{t->GetName()} == "BSFlattenedBoneTree") return static_cast<RE::BSFlattenedBoneTree*>(o);
        if (auto* n = o->IsNode()) for (auto& c : n->children) if (auto* found = row(c.get())) return found;
        return nullptr;
    }
    // How much further away the ball is held, so that the player does not walk inside what sticks to it.
    float room() const {
        float most = 0;
        for (const auto& [id, b] : carried) most = std::max(most, b.size);
        most = std::max(most*.6f, (widest - 30)*.5f);       // a car
        return std::min(most + std::min(carried.size(), std::size_t{40})*.3f, 50.f);
    }
    bool carry(RE::NiNode* ball, RE::Actor* who, RE::NiAVObject* shape, const Vec* place) {
        auto* copy = copyOf(shape);
        if (!copy) return false;
        freeze(shape, copy);
        if (auto* race = who->race) {
            const auto* npc = who->GetNPC();
            const bool  she = npc && npc->actorData.actorBaseFlags.all(RE::ACTOR_BASE_DATA::Flag::kFemale);
            const char* path = race->skeletonModel[she].GetModel();
            if (!path || !*path) path = race->skeletonModel[0].GetModel();
            RE::NiPointer<RE::NiNode>      skeleton;
            RE::BSModelDB::DBTraits::ArgsType how{};
            how.prepareAfterLoad = true;
            if (path && *path && RE::BSModelDB::Demand(path, &skeleton, how) == RE::BSResource::ErrorCode::kNone && skeleton) {
                stretch(copy, skeleton.get());
                if (auto* all = row(copy); all && all->bone)
                    for (int i = 0; i < all->boneCount; ++i)
                        if (auto& o = all->bone[i]; !o.name.empty())
                            if (const auto* made = skeleton->GetObjectByName(o.name)) o.local = made->local;
            }
        }
        const auto&  b = ball->world;
        const float  scale = shape->world.scale/b.scale;
        for (int i = 0; i < 3; ++i) copy->local.rotate[i] = {i == 0 ? 1.f : 0.f, i == 1 ? 1.f : 0.f, i == 2 ? 1.f : 0.f, 0};
        copy->local.translate = {0, 0, 0};
        copy->local.scale = scale;
        Bones       stiff{copy, true};
        const Bones lying{shape};
        // What is much bigger than a man is shown smaller, or nothing but the beast would be on the screen.
        float reach = 0, low = 0;
        for (const auto& p : stiff.at) reach = std::max(reach, (p - stiff.middle).len());
        for (const auto& p : lying.at) low = std::max(low, lying.middle.z - p.z);
        const float shown = shrink(reach, 80);
        copy->local.scale = scale*shown;
        stiff.middle = stiff.middle*shown;
        const Vec   out = lying.middle - Vec{b.translate.x, b.translate.y, b.translate.z};
        const Vec   side = place ? *place : unit(Vec{out.dot({b.rotate[0][0], b.rotate[0][1], b.rotate[0][2]}), out.dot({b.rotate[1][0], b.rotate[1][1], b.rotate[1][2]}), out.dot({b.rotate[2][0], b.rotate[2][1], b.rotate[2][2]})});
        const int   n = static_cast<int>(carried.size());
        const Quat  q = Quat::turn(side, n*2.4f)*between(stiff.thin*(n%3 == 2 ? -1.f : 1.f), side);      // some lie on their faces
        const Vec   row[]{q.apply({1, 0, 0}), q.apply({0, 1, 0}), q.apply({0, 0, 1})};
        for (int r = 0; r < 3; ++r) copy->local.rotate[r] = {row[r].x, row[r].y, row[r].z, 0};
        const Vec at = side*(Layer::radius + layer.height(side) + 2) - q.apply(stiff.middle);
        copy->local.translate = {at.x, at.y, at.z};
        const float size = shape->worldBound.fRadius/b.scale*.35f*shown;                 // long and flat
        add(ball, copy, side, size);
        const auto home = who->GetPosition();
        carried[who->GetFormID()] = {pieces.back(), side, size, lying.middle - Vec{home.x, home.y, home.z}, low};
        return true;
    }
    void fetch(RE::NiNode* ball, float dt) {
        while (!fetching.empty() && coming.size() < 4) {
            const auto id = fetching.front();
            fetching.pop_front();
            auto* gone = RE::TESForm::GetFormByID<RE::Actor>(id);
            if (gone && ash(gone)) {
                const auto  pile = pileOf(gone);
                const char* path = pile && pile->GetObjectReference() ? model(pile->GetObjectReference()) : nullptr;
                if (path && show(ball, path)) carried[id] = {pieces.back(), latest, 20, {}, -1};
                continue;
            }
            if (gone && callScript("Fetch", static_cast<std::int32_t>(id))) coming.push_back({id, 0, 0});
        }
        bool one = false;                                    // in a frame
        std::erase_if(coming, [&](Fetch& f) {
            auto* who = RE::TESForm::GetFormByID<RE::Actor>(f.id);
            auto* shape = who ? who->Get3D() : nullptr;
            f.age += dt;
            if (!who) return true;
            if (!shape && f.age > 10) {
                if (++missed[f.id] < 6) fetching.push_back(f.id);
                return true;
            }
            if (!shape || (f.seen += dt) < .2f || one) return false;      // seen for the first time, the bones are not in place yet
            const Vec out = spread(placed++);
            carry(ball, who, shape, &out);
            return one = true;
        });
    }
    // They come down where the ball is, one after the other. Goes on with the ball put away.
    void pour(float dt) {
        if (falling.empty() || (pouring += dt) < .25f) return;
        pouring = 0;
        const auto [id, to, loot] = falling.front();
        falling.pop_front();
        callScript("Put", static_cast<std::int32_t>(id), to.x, to.y, to.z, loot);
    }
    // The picture is not saved. After loading, the ball is covered again from what lies in the hold.
    void plan(RE::NiNode* ball) {
        clearPieces();
        for (const auto id : load()) {
            const auto known = carried.find(id);
            if (known == carried.end()) fetching.push_back(id);
            else ball->AttachChild(known->second.copy.get(), true), pieces.push_back(known->second.copy), layer.add(known->second.side, known->second.size);
        }
        const auto unseen = hidden();
        for (const auto& [thing, n] : contents()) {
            const char* path = thing ? model(thing) : nullptr;
            const auto  less = unseen.find(thing);
            const auto  seen = n - (less == unseen.end() ? 0 : std::min(n, less->second));
            for (std::uint32_t i = 0, m = path ? copies(thing, seen) : 0; i < m; ++i) waiting.emplace_back(path);
        }
        for (const auto id : looks)
            if (auto* kind = RE::TESForm::GetFormByID<RE::TESBoundObject>(id))
                if (const char* path = model(kind)) waiting.emplace_back(path);
    }
    void dress(RE::NiNode* ball) {
        const std::string path = std::move(waiting.front());
        waiting.pop_front();
        show(ball, path);
    }
    bool show(RE::NiNode* ball, const std::string& path) {
        auto [known, fresh] = models.try_emplace(path);
        auto& source = known->second;
        if (fresh) {
            RE::BSModelDB::DBTraits::ArgsType how{};
            how.prepareAfterLoad = how.performProcess = how.loadTextures = how.createFadeNode = true;
            if (RE::BSModelDB::Demand(path.c_str(), &source.node, how) != RE::BSResource::ErrorCode::kNone) source.node = nullptr;
        }
        auto* copy = source.node ? copyOf(source.node.get()) : nullptr;
        if (!copy) return false;
        if (!source.size) {
            RE::NiUpdateData data{};
            copy->Update(data);
            source.size = std::max(.5f, copy->worldBound.fRadius);
        }
        const int   i = placed++;
        const Vec   out = spread(i);
        const Quat  q = between(Z, out)*Quat::turn(Z, i*1.7f);
        const Vec   row[]{q.apply({1, 0, 0}), q.apply({0, 1, 0}), q.apply({0, 0, 1})};
        for (int r = 0; r < 3; ++r) copy->local.rotate[r] = {row[r].x, row[r].y, row[r].z, 0};
        const float far = Layer::radius - 1 + layer.height(out);
        copy->local.translate = {out.x*far, out.y*far, out.z*far};
        const float shown = shrink(source.size, 75);
        copy->local.scale *= shown/ball->world.scale;      // the ball is scaled, the things on it are not
        add(ball, copy, out, source.size*shown/ball->world.scale);
        return true;
    }
    // The script takes an eighth of a second to remove a thing from the ground. Until then it would be seen twice.
    static void hide(RE::NiAVObject* shape, bool away = true) {
        if (shape) shape->SetAppCulled(away);
    }
    // The script has the last word. What it left lying, a quest item for one, comes off the ball again.
    void settle(float dt) {
        std::erase_if(leaving, [&](Leaving& l) {
            auto* r = RE::TESForm::GetFormByID<RE::TESObjectREFR>(l.id);
            if (!r || !r->IsDisabled()) return (l.age += dt) > 3;
#ifdef SRC_DIAGNOSTICS
            REX::INFO("lag {:08X}: gone {} ms after the touch", l.id, since(l.id));
#endif
            if (const auto known = scraps.find(l.kind->GetFormID()); known != scraps.end()) {
                for (const auto& [part, n] : known->second.parts) hold->AddObjectToContainer(part, nullptr, n, nullptr, RE::ITEM_REMOVE_REASON::kNone);
                looks.push_back(known->first);
            }
            return true;
        });
        std::erase_if(doubts, [&](Doubt& d) {
            auto* r = RE::TESForm::GetFormByID<RE::TESObjectREFR>(d.id);
            if (!r || r->IsDeleted() || r->IsDisabled() || !r->Get3D()) return true;
            if ((d.age += dt) < 2) return false;
            hide(r->Get3D(), false);
            if (d.piece && d.piece->parent) d.piece->parent->DetachChild(d.piece.get());
            std::erase(pieces, d.piece);
            carried.erase(d.id);
            ++kept;
            return true;
        });
    }
    // Legendary things are never sold and never go into the workshop. The player gets them before the rest is moved.
    static bool legendary(const RE::BGSInventoryItem::Stack& s) { return s.extra && s.extra->GetLegendaryMod(); }
    static int legends(const RE::TESObjectREFR* in) { return amount(in, [](auto&, auto& s) { return legendary(s); }); }
    int personalIn(const RE::TESObjectREFR* in) const { return amount(in, [&](auto& item, auto& s) { return shown(item.object) || quest(s.extra.get()); }); }
    static int amount(const RE::TESObjectREFR* in, auto&& which) {
        auto* list = in ? in->inventoryList : nullptr;
        if (!list) return 0;
        const RE::BSAutoReadLock lock{list->rwLock};
        int n = 0;
        for (auto& item : list->data)
            for (auto* s = item.stackData.get(); s; s = s->nextStack.get())
                if (which(item, *s)) n += static_cast<int>(s->GetCount());
        return n;
    }
    // False when something would not come along.
    static bool give(RE::TESObjectREFR* from, RE::TESObjectREFR* to, auto&& which) {
        for (int left = amount(from, which); left > 0;) {
            RE::TESBoundObject* thing{};
            std::uint32_t       at{}, n{};
            {
                const RE::BSAutoReadLock lock{from->inventoryList->rwLock};
                for (auto& item : from->inventoryList->data) {
                    std::uint32_t i = 0;
                    for (auto* s = item.stackData.get(); s && !thing; s = s->nextStack.get(), ++i)
                        if (which(item, *s)) thing = item.object, at = i, n = s->GetCount();
                    if (thing) break;
                }
            }
            if (!thing) return false;
            RE::TESObjectREFR::RemoveItemData one{thing, static_cast<std::int32_t>(n)};
            one.stackData.push_back(at);
            one.otherContainer = to;
            from->RemoveItem(one);
            const int now = amount(from, which);
            if (now >= left) return false;
            left = now;
        }
        return true;
    }
    bool pocket(RE::TESObjectREFR* from) const {
        return give(from, RE::PlayerCharacter::GetSingleton(), [&](auto& item, auto& s) { return shown(item.object) || quest(s.extra.get()); });
    }
    int rare() const {
        int n = legends(hold);
        for (const auto id : load()) n += legends(RE::TESForm::GetFormByID<RE::TESObjectREFR>(id));
        return n;
    }
    std::uint32_t count() const {
        auto* list = hold ? hold->inventoryList : nullptr;
        if (!list) return 0;
        const RE::BSAutoReadLock lock{list->rwLock};
        std::uint32_t n = 0;
        for (auto& item : list->data) n += item.GetCount();
        return n;
    }

    // free(a, b) tells whether nothing solid stands between two points.
    void update(const Follower& ball, RE::NiNode* node, RE::PlayerCharacter* p, const std::function<bool(Vec, Vec)>& free, bool menu, float dt) {
        if (!hold) return;
        if (!dressed) {
            plan(node);
            dressed = true;
        }
        // A full ball takes some moments to cover after a load. No frame gets more than two milliseconds of it.
        for (const auto since = std::chrono::steady_clock::now(); !waiting.empty() && std::chrono::steady_clock::now() - since < std::chrono::milliseconds(2);) dress(node);
        if (waiting.empty()) models.clear();
        if (menu) return;
        settle(dt);
        unpack(p, dt);
        fetch(node, dt);
        if (choosing || box.id) return;
        if ((looked += dt) > 4 && on(kTidy)) {
            looked = 0;
            if (home(p)) callScript("Look");
            else if (ours) ours->value = 0;
        }
        sound += dt, scan += dt;
        for (auto& [id, age] : asked) age += dt;
        if (scan > .1f) {
            scan = 0;
            near.clear();
            std::erase_if(asked, [&](const auto& a) {
                auto* f = a.second > 3 ? RE::TESForm::GetFormByID(a.first) : nullptr;
                auto* who = f && stripped.contains(a.first) ? f->As<RE::Actor>() : nullptr;
                return a.second > 3 && (!f || (who && who->IsDead(true)));      // robbed once alive, and once more when dead
            });
            std::fill(std::begin(refused), std::end(refused), 0);
            std::erase_if(dropped, [&](auto& d) {
                auto* r = RE::TESForm::GetFormByID<RE::TESObjectREFR>(d.first);
                if (!r) return true;
                if ((d.second += .1f) < 15) return false;      // it may still be on its way
                const auto at = r->GetPosition();
                return r->Get3D() && (Vec{at.x, at.y, at.z} - ball.centre).len() > 400;
            });
            // The big ones are wide, and the game may have them far from where their bones lie.
            RE::TES::GetSingleton()->ForEachReferenceInRange(RE::NiPoint3{ball.centre.x, ball.centre.y, ball.centre.z}, 900, [&](RE::TESObjectREFR* r) {
                const auto there = r->GetPosition();
                if (const float far = (Vec{there.x, there.y, there.z} - ball.centre).len(); far > 260) {
                    auto* shape = far < 500 || r->As<RE::Actor>() ? r->Get3D() : nullptr;
                    if (!shape || shape->worldBound.fRadius < 100 || (Vec{shape->worldBound.center.x, shape->worldBound.center.y, shape->worldBound.center.z} - ball.centre).len() > shape->worldBound.fRadius + 160) return RE::BSContainer::ForEachResult::kContinue;
                }
                if (!arrived && r->As<RE::Actor>() && r->IsDead(true)) dropped[r->GetFormID()] = 15;
                if (!asked.contains(r->GetFormID())) {
                    const auto why = judge(r);
#ifdef SRC_DIAGNOSTICS
                    if (auto* a = r->As<RE::Actor>(); a && !a->IsPlayerRef() && r->Get3D()) {
                        static std::unordered_map<std::uint32_t, int> told;
                        if (auto [it, fresh] = told.try_emplace(r->GetFormID(), -1); it->second != why + 100*a->IsDead(true)) {
                            it->second = why + 100*a->IsDead(true);
                            const auto* npc = a->GetNPC();
                            REX::INFO("body {:08X}, verdict {}, dead {}, essential {}, unique {}, turret {}, radius {:.0f}, state {}, ash {}, alias {}, base {:08X}, pile {}", r->GetFormID(), static_cast<int>(why), a->IsDead(true), npc && npc->IsEssential(), npc && npc->IsUnique(),
                                turret && a->HasKeyword(turret), r->Get3D()->worldBound.fRadius, static_cast<int>(a->lifeState), r->extraList && r->extraList->HasType(RE::EXTRA_DATA_TYPE::kAshpileRef), quest(r->extraList.get()), npc ? npc->GetFormID() : 0, tellPile(a));
                        }
                    }
#endif
                    ++refused[why];
                    if (why == kTaken || why == kPocket) near.emplace_back(r);
                }
                return RE::BSContainer::ForEachResult::kContinue;
            });
            arrived = true;
        }
        int now = 0;
        for (auto& r : near) {
            if (now == perFrame) break;
            auto* shape = r ? r->Get3D() : nullptr;
            if (!shape || r->IsDisabled() || r->IsDeleted() || asked.contains(r->GetFormID())) continue;
            const auto& c = shape->worldBound.center;
            const float size = shape->worldBound.fRadius;
            if (auto* who = r->As<RE::Actor>()) {
                const auto pile = who->IsDead(true) ? pileOf(who) : nullptr;
                if (pile) {
                    auto* heap = pile->Get3D();
#ifdef SRC_DIAGNOSTICS
                    if (static float told = 1e9f; heap) {
                        const Vec   at = nearest(pile.get(), heap, ball.centre);
                        const float d = (at - ball.centre).len();
                        if (d < told - 20 || d > told + 200) told = d, REX::INFO("wreck {:08X}: {:.0f} away, {:.0f} {:.0f} {:.0f} from the ball, doubts {}", pile->GetFormID(), d, at.x - ball.centre.x, at.y - ball.centre.y, at.z - ball.centre.z, doubts.size());
                    }
#endif
                    if (!heap || !ball.touches(nearest(pile.get(), heap, ball.centre), 6) || !doubts.empty()) continue;
                    if (judge(who) != kTaken || !pocket(who) || !callScript("Carry", static_cast<std::int32_t>(who->GetFormID()), static_cast<std::int32_t>(pile->GetFormID()))) continue;
                    last = who->GetFormID();
                    asked[last] = 0;
                    if (stick(node, heap)) carried[last] = {pieces.back(), latest, heap->worldBound.fRadius*.35f, {}, -1};
                    p->PlayPickUpSound(hold->GetObjectReference(), true, false);
                    break;
                }
                if (!ball.touches({c.x, c.y, c.z}, size + 20)) continue;
                const Vec at = Bones{shape}.nearest(ball.centre);
                if (!ball.touches(at, 10 + std::max(0.f, size - 90)*.2f)) continue;      // the flesh of the big ones is far from their bones
                const Vec way = at + Z*10 - ball.centre;
                if (!free(ball.centre, ball.centre + way*.85f)) {
                    ++refused[kWall];
                    continue;
                }
                if (!who->IsDead(true)) {
                    if (!doubts.empty() || judge(who) != kTaken) continue;       // one thing after the other, as with a box
                    last = who->GetFormID();
                    box = {last, 0, false, contents()};
                    asked[last] = 0;
                    if (callScript("Rob", static_cast<std::int32_t>(last), loot(who))) ++robbed, stripped.insert(last);
                    else box = {};
                    break;
                }
                if (judge(who) != kTaken || !pocket(who) || !callScript("Carry", static_cast<std::int32_t>(who->GetFormID()), 0)) continue;
                last = who->GetFormID();
                asked[last] = 0;
                if (carry(node, who, shape, nullptr)) doubts.push_back({last, pieces.back(), 0});
                if (sound > .07f) {
                    p->PlayPickUpSound(hold->GetObjectReference(), true, false);
                    sound = 0;
                }
                break;                                       // no more than one in a frame
            }
            if (const auto type = r->GetObjectReference()->GetFormType(); type == RE::ENUM_FORM_ID::kMSTT || type == RE::ENUM_FORM_ID::kSTAT || type == RE::ENUM_FORM_ID::kSCOL) {
                const Vec at = nearest(r.get(), shape, ball.centre);
                if (!ball.touches(at, 4)) continue;
#ifdef SRC_DIAGNOSTICS
                touched.try_emplace(r->GetFormID(), std::chrono::steady_clock::now());
#endif
                if (!free(ball.centre, ball.centre + (at - ball.centre)*.85f)) {
                    ++refused[kWall];
                    continue;
                }
                last = r->GetFormID();
                asked[last] = 0;
                if (!callScript("Scrap", static_cast<std::int32_t>(last), home(r.get()))) continue;
                leaving.push_back({last, r->GetObjectReference(), 0});
#ifdef SRC_DIAGNOSTICS
                REX::INFO("lag {:08X}: stuck {} ms after the touch", last, since(last));
#endif
                if (stick(node, shape)) hide(shape), doubts.push_back({last, pieces.back(), 0});
                if (sound > .07f) {
                    p->PlayPickUpSound(hold->GetObjectReference(), true, false);
                    sound = 0;
                }
                ++taken, ++now;
                continue;
            }
            if (!ball.touches({c.x, c.y, c.z}, size*.5f)) continue;
            if (r->GetObjectReference()->GetFormType() == RE::ENUM_FORM_ID::kCONT) {
                // The ray would end on the box itself, so it goes to the side that looks at the ball.
                const Vec middle{c.x, c.y, c.z}, way = ball.centre - middle;
                if (!free(ball.centre, middle + unit(way)*std::min(size, way.len()*.9f))) {
                    ++refused[kWall];
                    continue;
                }
                if (!doubts.empty()) continue;              // what was just picked up has to arrive in the hold first
                pocket(r.get());
                box = {r->GetFormID(), 0, false, contents()};
                asked[r->GetFormID()] = 0;
                if (!callScript("Empty", static_cast<std::int32_t>(r->GetFormID()), on(kBoxesLocked))) box = {};
                break;
            }
            // Not through a wall. The upper side of the thing counts, since a thing on the floor lies half in it.
            const Vec top{c.x, c.y, c.z + size*.5f + 4};
            if (!free(ball.centre, top) && !free(ball.feet + Z*80, top)) {
                ++refused[kWall];
                continue;
            }
            auto* base = r->GetObjectReference();
            if (const auto why = judge(r.get()); why == kPocket) {
                if (callScript("Pocket", static_cast<std::int32_t>(r->GetFormID()), base->GetFormType() == RE::ENUM_FORM_ID::kBOOK)) asked[r->GetFormID()] = 0, ++now;
                continue;
            }
            if (!callScript("Take", static_cast<std::int32_t>(r->GetFormID()))) continue;
            asked[r->GetFormID()] = 0;
#ifdef SRC_DIAGNOSTICS
            const auto* owner = r->GetOwner();
            auto*       x = r->extraList.get();
            REX::INFO("taking {:08X}, base {:08X}, owner {:08X}, owner data {}, crime {}, has owner {}", r->GetFormID(), base->GetFormID(), owner ? owner->GetFormID() : 0,
                x && x->HasType(RE::EXTRA_DATA_TYPE::kOwnership), r->IsCrimeToActivate(), r->GetHasOwner());
#endif
            last = r->GetFormID();
            if (stick(node, shape)) hide(shape), doubts.push_back({r->GetFormID(), pieces.back(), 0});
            if (sound > .07f) {
                p->PlayPickUpSound(base, true, false);
                sound = 0;
            }
            ++taken;
            ++now;
        }
    }
    // What the Star Keeper pays for everything in the hold, like any trader. Caps are counted whole. A gun is worth what it is
    // worth with the parts that are on it.
    std::pair<int, int> worth() const {
        int   things = 0, caps = 0, ignored = 0;
        float value = 0;
        count(hold, things, caps, value);
        for (const auto id : looks)                         // a car is one thing, not its steel
            if (const auto known = scraps.find(id); known != scraps.end()) {
                ++things;
                for (const auto& [part, n] : known->second.parts) things -= n;
            }
        for (const auto id : load()) {
            auto* who = RE::TESForm::GetFormByID<RE::Actor>(id);
            value += bodyValue(who);
            count(who, ignored, caps, value);               // what it carries
        }
        return {std::max(0, things), caps + static_cast<int>(price(value, trader))};
    }
    void count(RE::TESObjectREFR* in, int& things, int& caps, float& value) const {
        auto* list = in ? in->inventoryList : nullptr;
        if (!list) return;
        const RE::BSAutoReadLock lock{list->rwLock};
        for (auto& item : list->data) {
            if (!item.object) continue;
            if (!item.object->GetPlayable(nullptr)) continue;
            things += static_cast<int>(item.GetCount());
            if (item.object->GetFormID() == 0xF) {
                caps += static_cast<int>(item.GetCount());
                continue;
            }
            for (auto* s = item.stackData.get(); s; s = s->nextStack.get()) {
                if (legendary(*s)) continue;
                auto* own = s->extra ? s->extra->GetByType<RE::ExtraInstanceData>() : nullptr;
                const auto one = static_cast<std::int32_t>(RE::TESValueForm::GetFormValue(item.object, own ? own->data.get() : nullptr));
                value += static_cast<float>(std::max(0, one))*static_cast<float>(s->GetCount());
            }
        }
    }
    // All a player could take from a body by hand. Somebody alive in power armor loses its plates and nothing else.
    std::vector<std::int32_t> loot(RE::TESObjectREFR* in) const {
        std::vector<std::int32_t> all;
        const auto* who = in ? in->As<RE::Actor>() : nullptr;
        // The living keep the clothes of their kind, the game would dress them again at once.
        const bool  alive = who && !who->IsDead(true);
        const bool  plates = alive && RE::PowerArmor::ActorInPowerArmor(*who);
        auto* list = in ? in->inventoryList : nullptr;
        if (!list) return all;
        const RE::BSAutoReadLock lock{list->rwLock};
        for (auto& item : list->data)
            if (item.object && item.object->GetPlayable(nullptr) && all.size() < 120 && (!plates || (plate && wears(item.object, plate))) && !(alive && !plates && worn(item)) && !shown(item.object)) all.push_back(static_cast<std::int32_t>(item.object->GetFormID()));
        return all;
    }
    static bool worn(const RE::BGSInventoryItem& item) {
        for (auto* s = item.stackData.get(); s; s = s->nextStack.get())
            if (s->extra && s->extra->HasType(RE::EXTRA_DATA_TYPE::kOutfitItem)) return true;
        return false;
    }
    static bool wears(RE::TESBoundObject* thing, RE::BGSKeyword* k) {
        auto* armor = thing->As<RE::TESObjectARMO>();
        return armor && armor->HasKeyword(k, nullptr);
    }
    void open() {
        if (hold && !choosing && !empty()) choosing = true, asking = 0;
    }
    bool empty() const { return !count() && load().empty(); }
    // Nothing is picked up between the key and the answer, so what was counted is what is launched.
    // Returns true when the ball goes up.
    bool answer(const Follower& ball, float dt) {
        const float said = reply ? reply->value : 0;
        if (said == 5 || said == 6) {       // the script waits for the zero
            // 5: the player gets the legendary things. The game shows each of them large and stands still meanwhile, so for a
            // launch they wait in the hold until the picture is over. 6: they come off the bodies, and the rest in the hold goes.
            auto* p = RE::PlayerCharacter::GetSingleton();
            const auto which = [](auto&, auto& s) { return legendary(s); };
            RE::TESObjectREFR* to = said == 5 ? p : hold;
            for (const auto id : load()) if (auto* r = RE::TESForm::GetFormByID<RE::TESObjectREFR>(id)) give(r, to, which);
            if (said == 5) give(hold, p, which);
            else give(hold, nullptr, [](auto&, auto& s) { return !legendary(s); });
        }
        if (said) reply->value = 0;
#ifdef SRC_DIAGNOSTICS
        if (said) REX::INFO("answer {} choosing {} asking {:.2f}", said, choosing, asking);
#endif
        if (said == 5) dressed = false;     // they are off the ball now
        if (said == 5 || said == 6) return false;
        if (said == 4) {                    // a box is empty
            box.done = true;
            return false;
        }
        if (said == 1 || said == 2) looks.clear();
        if (said == 1 || said == 2)
            for (int i = 0; const auto id : load()) {
                if (said == 2) {
                    const auto  known = carried.find(id);
                    const float turn = 2.4f*i, wide = 18 + 8*std::sqrt(static_cast<float>(i));
                    const bool  seen = known != carried.end();
                    const bool  pile = seen && known->second.low < 0;
                    const Vec   to{ball.centre.x + wide*std::cos(turn), ball.centre.y + wide*std::sin(turn), ball.feet.z + (pile ? 2 : std::max(55.f, seen ? known->second.low + 25 : 0))};
                    falling.push_back({id, seen ? to - known->second.off : to, loot(RE::TESForm::GetFormByID<RE::TESObjectREFR>(id))});
                    ++i;
                }
                dropped[id] = 0;
                asked.erase(id);
                carried.erase(id);
            }
        if (said == 1) {
            // The script may have emptied its list already.
            for (const auto& [id, body] : carried) dropped[id] = 0, asked.erase(id);
            carried.clear();
            choosing = false;
            return true;
        }
        if (said) choosing = false, dressed = said == 3, onward = said == 3;
        if (choosing && asking >= 0 && (asking += dt) > .15f && doubts.empty() && leaving.empty() && !box.id) {
            const auto [things, caps] = worth();
            choosing = callScript("Ask", things, static_cast<int>(load().size()), caps, rare());
            asking = -1;
#ifdef SRC_DIAGNOSTICS
            REX::INFO("asked: {} things, {} caps, sent {}", things, caps, choosing);
#endif
        }
        return false;
    }
};
}
