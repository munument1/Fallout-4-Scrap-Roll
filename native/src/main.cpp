// SPDX-License-Identifier: GPL-3.0-only
// Scrap Roll Collector: while the Scrap Roll weapon is equipped, one ball rolls along with the player and picks up loose things.
// The ball is a picture in the scene, not a reference. It has no collision and is never saved. Movement, camera and
// controls are left alone. Built on CommonLibF4 (GPL-3.0 with its modding exception).
#include <F4SE/F4SE.h>
#include <RE/Fallout.h>
#include <algorithm>
#include <chrono>
#include <format>
#include <string>
#include <utility>
#include <vector>
#include <spdlog/spdlog.h>
#include "arms.hpp"
#include "collect.hpp"
#include "scene.hpp"

F4SE_PLUGIN_VERSION = []() noexcept {
    F4SE::PluginVersionData v{};
    v.PluginVersion({0, 2, 0, 0});
    v.PluginName("ScrapRollCollector");
    v.AuthorName("Party1Noodle");
    v.UsesAddressLibrary(true);
    v.UsesAddressLibraryNG(true);
    v.IsLayoutDependent(true);
    v.IsLayoutDependentNG(true);
    v.CompatibleVersions({F4SE::RUNTIME_1_10_163, F4SE::RUNTIME_1_10_984, F4SE::RUNTIME_1_11_240});
    return v;
}();

#ifdef SRC_DIAGNOSTICS
unsigned long watchFaults(void (*)(const std::string&));
#endif

namespace {
using Clock = std::chrono::steady_clock;
using src::Vec;
constexpr auto plugin = "ScrapRollCollector.esp";
constexpr auto model = "ScrapRoll\\Collector\\Ball.nif";
constexpr std::uint32_t weaponID = 0x801;

Vec           vec(const RE::NiPoint3& p) { return {p.x, p.y, p.z}; }
RE::NiPoint3  point(Vec p) { return {p.x, p.y, p.z}; }

// The ball keeps clear of the crosshair in first person, where a ball straight ahead would fill the lower half of the view.
src::Place third{88, 0}, first{92, -66};
// The keywords that the skins from the workbench put on the weapon. Same table as in collector/gear.py. No keyword is the plain ball.
struct Skin { std::uint32_t id; const char* model; RE::BGSKeyword* key; } skins[]{{0x831, "ScrapRoll\\Collector\\BallBeach.nif"}, {0x832, "ScrapRoll\\Collector\\BallMelon.nif"},
    {0x833, "ScrapRoll\\Collector\\BallAtomic.nif"}, {0x834, "ScrapRoll\\Collector\\BallNight.nif"}, {0x835, "ScrapRoll\\Collector\\BallBrass.nif"}};
const Skin *skin{}, *worn{};        // the one on the weapon, the one that is shown
#ifdef SRC_DIAGNOSTICS
int forced{-1};                     // the test shows a skin without going to a workbench
#endif
float flight{-1}, grown{1};         // seconds since the launch, -1 on the ground; share of its size the next ball has reached
constexpr float airborne = 1.8f;
float meeting{-1};                // seconds since the script was asked to fetch the Star Keeper for the very first ball
float falling{-1};                // seconds since that ball came down out of the sky
Vec   launched{};

src::Follower             ball{64};
src::Arms                 arms;
src::Collector            collector;
src::Scene                scene;
bool                      skip{};          // a key was pressed during the picture
RE::NiPointer<RE::NiNode> node;
RE::TESForm*              weapon{};
bool                      loading{true}, missing{};
int                       dressedAs{-1};   // what the script was last told about the hat, -1 after loading
int                       playing{-1};     // the same for the music
float                     since{};         // seconds since the weapon was last seen to change
Clock::time_point         last{};
float                     cost{};          // milliseconds spent on the last frame

// With the weapon drawn the player's own arms are in front of the chest. A ray of the same collision group passes through
// them, or they would count as a wall at every step and pull the ball into the player.
struct Ground final : src::World {
    RE::TESObjectCELL* cell;
    std::uint32_t      own;
    Ground(RE::TESObjectCELL* c, RE::Actor* p) : cell(c), own(p->GetCurrentCollisionGroup() << 16) {}
    std::optional<float> ray(Vec a, Vec b) const {
        RE::bhkPickData pick;
        pick.SetStartEnd(point(a), point(b));
        pick.castQuery.m_filterData.m_collisionFilterInfo = static_cast<std::uint32_t>(RE::COL_LAYER::kLOS) | own;
        (void)cell->Pick(pick);
        if (!pick.HasHit()) return {};
        const float f = pick.GetHitFraction();
        return f >= 0 && f <= 1 ? std::optional(f) : std::nullopt;
    }
    std::optional<float> floor(Vec a, float fall) const override {
        if (auto f = ray(a, a - src::Z*fall)) return a.z - fall**f;
        return {};
    }
    std::optional<float> wall(Vec a, Vec d, float reach) const override {
        if (auto f = ray(a, a + d*reach)) return reach**f;
        return {};
    }
};

bool equipped(RE::PlayerCharacter* p) {
    auto* process = p->currentProcess ? p->currentProcess->middleHigh : nullptr;
    if (!weapon || !process) return false;
    const RE::BSAutoLock lock{process->equippedItemsLock};
    for (auto& e : process->equippedItems)
        if (e.item.object == weapon) {
            auto* data = e.item.instanceData.get();
            auto* words = data ? data->GetKeywordData() : nullptr;
            skin = nullptr;
            for (auto& s : skins)
                if (words && s.key && words->HasKeyword(s.key)) skin = &s;
#ifdef SRC_DIAGNOSTICS
            if (forced >= 0) skin = forced ? &skins[std::min(forced, 5) - 1] : nullptr;
#endif
            return true;
        }
    return false;
}
// Entering first person, the game hides the player's body as a whole, and the ball hangs in it. So the parts of the body are
// hidden one by one and the body itself is not. The picture stays the same, except that the ball is there.
RE::NiPointer<RE::NiNode>                  hollow;
std::vector<RE::NiPointer<RE::NiAVObject>> veiled;
void fill() {
    if (!hollow) return;
    auto* camera = RE::PlayerCamera::GetSingleton();
    hollow->SetAppCulled(camera && camera->QCameraEquals(RE::CameraState::kFirstPerson));
    for (auto& part : veiled) part->SetAppCulled(false);
    veiled.clear();
    hollow = nullptr;
}
void hollowOut(RE::NiNode* body, bool close = false) {
    if (hollow.get() != body) {
        fill();
        if (!close && !body->GetAppCulled()) return;
        hollow = RE::NiPointer<RE::NiNode>(body);
    }
    // Every frame, because changing clothes brings new parts.
    for (auto& part : body->children)
        if (part && part != node && !part->GetAppCulled()) {
            part->SetAppCulled(true);
            veiled.emplace_back(part.get());
        }
    body->SetAppCulled(false);
}
// With a wall behind the player, the camera comes so close that the game makes the player invisible, and the ball with them. Then
// the body is hidden as in first person and the ball stays.
bool crowded = false;
#ifdef SRC_DIAGNOSTICS
bool filming = false;                           // the camera of the film is elsewhere
#endif
void crowd(RE::NiNode* body, const Vec& feet) {
    const auto* camera = RE::PlayerCamera::GetSingleton();
    const auto* head = body ? body->GetObjectByName("Head") : nullptr;
    if (!camera || !camera->cameraRoot || !camera->QCameraEquals(RE::CameraState::k3rdPerson)) {
        crowded = false;
        return;
    }
    // Pushing, the player leans forward and the head is away from the body, so either of them counts.
    const auto eye = src::Scene::from(camera->cameraRoot->world.translate);
    const float more = crowded ? 8.f : 0.f;
    crowded = (head && (eye - src::Scene::from(head->world.translate)).len() < 44 + more) || (eye - feet - src::Z*118).len() < 38 + more;
}
void hide() {
    scene.stop();
    fill();
    arms.release();
    if (flight >= 0) collector.dressed = false;
    flight = meeting = falling = -1, grown = 1;
    if (node && node->parent) node->parent->DetachChild(node.get());
    ball.reset();
}
RE::NiPointer<RE::NiNode> load(const char* path) {
    RE::BSModelDB::DBTraits::ArgsType how{};
    how.prepareAfterLoad = how.performProcess = how.loadTextures = true;
    how.createFadeNode = true;          // a model under a plain node is placed but never drawn
    RE::NiPointer<RE::NiNode> source;
    const auto result = RE::BSModelDB::Demand(path, &source, how);
    // The engine keeps the loaded model for itself and shows copies of it. So do we.
    auto* copy = source ? source->Clone() : nullptr;
    if (result != RE::BSResource::ErrorCode::kNone || !copy || !copy->IsNode()) {
        REX::ERROR("{} did not load ({})", path, static_cast<int>(result));
        return nullptr;
    }
    return RE::NiPointer<RE::NiNode>(copy->IsNode());
}
// What the game itself does to every node it puts into the world. Otherwise the model starts out faded.
void solid(RE::NiNode* n) {
    if (auto* fade = n ? n->IsFadeNode() : nullptr) {
        fade->currentFade = fade->currentDecalFade = fade->previousMaxA = 1;
        fade->flags.flags |= 1ull << 37;
    }
}
bool show() {
    // Inside the player's own body. A node hung anywhere above the bodies is placed but never drawn.
    auto* body = RE::PlayerCharacter::GetSingleton()->Get3D(false);
    auto* root = body ? body->IsNode() : nullptr;
    if (!root) return false;
    if (node && skin != worn && flight < 0) {           // another look: what is on the ball goes over to the new one
        collector.clearPieces();
        collector.dressed = false;
        if (node->parent) node->parent->DetachChild(node.get());
        node = nullptr;
    }
    if (!node) {
        if (missing) return false;
        worn = skin;
        if (skin) node = load(skin->model);
        if (!node) node = load(model);
        if (!node) {
            missing = true;
            return false;
        }
    }
    if (node->parent != root) {
        if (node->parent) node->parent->DetachChild(node.get());
        root->AttachChild(node.get(), true);
    }
    solid(node.get());
    return true;
}
void pose() {
    // The rows of the game's matrix are the node's own axes, given in the world.
    const Vec axis[]{ball.spin.apply({1, 0, 0}), ball.spin.apply({0, 1, 0}), ball.spin.apply({0, 0, 1})};
    const auto& up = node->parent->world;
    const Vec   row[]{{up.rotate[0][0], up.rotate[0][1], up.rotate[0][2]}, {up.rotate[1][0], up.rotate[1][1], up.rotate[1][2]},
                      {up.rotate[2][0], up.rotate[2][1], up.rotate[2][2]}};
    Vec at = ball.centre;
    if (flight >= 0) at = launched + src::Z*(60*flight + 1500*flight*flight);
    const bool aloft = scene.aloft();
    if (aloft) at = scene.ball();
    if (falling >= 0) {                     // half a second down and one small hop
        const float d = falling/.5f, hop = std::clamp((falling - .5f)/.28f, 0.f, 1.f);
        at.z += d < 1 ? 1100*(1 - d*d) : 130*hop*(1 - hop);
    }
    at.z -= ball.radius*(1 - grown);
    const Vec   way = at - vec(up.translate);
    for (int i = 0; i < 3; ++i)
        for (int k = 0; k < 3; ++k) node->local.rotate[i][k] = axis[i].dot(row[k]);
    node->local.translate = {way.dot(row[0]), way.dot(row[1]), way.dot(row[2])};
    node->local.scale = meeting >= 0 || (scene.on() && scene.first && !aloft) ? .001f : aloft ? std::max(.001f, scene.size()) : std::max(grown, .02f);
    RE::NiUpdateData data{};
    node->Update(data);
}

// The model of the weapon is for the menus and the ground. In the hand it would be a second, tiny ball.
void emptyHand(RE::NiNode* body) {
    static const RE::BSFixedString name{"WEAPON"};
    auto* mount = body->GetObjectByName(name);
    if (auto* n = mount ? mount->IsNode() : nullptr)
        for (auto& child : n->children)
            if (child && !child->GetAppCulled()) child->SetAppCulled(true);
}
// The hat goes on with the ball and comes off with it. Quick changes back and forth are left out.
void hat(bool on, float dt) {
    static bool seen{};
    since = on == seen ? since + dt : 0;
    seen = on;
    if (since < .4f || dressedAs == static_cast<int>(on)) return;
    if (src::callScript("Wear", on)) dressedAs = on;
}

// The ball comes to the player after the vault: some seconds and some steps under the open sky of the Commonwealth.
// The steps keep it away from the ride up in the lift, where the player stands still.
// 0 at the start, 1 when the ball has been given, 2 from the moment it is first taken into the hand, 3 when nobody could come.
RE::TESGlobal* given() {
    static RE::TESGlobal* global{};
    if (!global)
        if (auto* f = RE::TESDataHandler::GetSingleton()->LookupForm(0x81A, plugin)) global = f->As<RE::TESGlobal>();
    return global;
}
void gift(RE::PlayerCharacter* p, RE::TESObjectCELL* cell, float dt) {
    static float          outside{};
    static RE::NiPoint3   from{};
    const bool there = given() && given()->value == 0 && !cell->IsInterior() && cell->worldSpace && cell->worldSpace->GetFormID() == 0x3C &&
                       p->DoGetSitSleepState() == RE::SIT_SLEEP_STATE::kNormal && !p->IsInCombat();
    const auto at = p->data.location;
    if (!there || outside == 0) from = at;
    outside = there ? outside + dt : 0;
    if (outside > 6 && std::hypot(at.x - from.x, at.y - from.y) > 300) {
        outside = 0;
        src::callScript("Gift");
    }
}
// Music as long as the ball is out, whichever songs the plugin lists. The script hands it to the game's own music player.
void music(bool on, float dt) {
    static bool  seen{};
    static float held{};
    on = on && collector.on(src::Collector::kMusic);
    held = on == seen ? held + dt : 0;
    seen = on;
    if (held < (on ? .2f : .8f) || playing == static_cast<int>(on)) return;
    if (src::callScript("Tune", on)) playing = on;
}

// The ball is out as long as its weapon is drawn. Putting it into the hand draws it. When the player puts it away with the
// long press of the reload key, or takes it out of the hand, and something is on the ball, the question comes. Whatever else
// lowers the weapon, a chair or a talk, only hides the ball.
struct Out {
    bool  known{}, has{}, out{}, shown{}, ask{};
    float key{9};                   // seconds since the long press
    float draw{-1}, next{}, late{};
} was;
bool drawn(RE::PlayerCharacter* p) {
    const auto s = p->weaponState;
    return s == RE::WEAPON_STATE::kWantToDraw || s == RE::WEAPON_STATE::kDrawing || s == RE::WEAPON_STATE::kDrawn;
}
bool wanted(RE::PlayerCharacter* p, bool has, bool menu, float dt) {
    const bool out = has && drawn(p);
    if (!was.known) was = {true, has, out, out};
    if (menu) return was.shown;
    was.key += dt;
    if (!was.has && has) was.draw = 4, was.next = std::max(was.next, .1f);
    const bool gone = was.has && !has, down = was.has && has && was.out && !out && was.key < 1.5f;
    // In a fight a quick change to a gun is not held up. What is on the ball stays there.
#ifdef SRC_DIAGNOSTICS
    static int told = -1;
    const int  state = (has ? 1 : 0) | (out ? 2 : 0) | (p->IsInCombat() ? 4 : 0) | (collector.choosing ? 8 : 0) | static_cast<int>(p->weaponState) << 4;
    if (state != std::exchange(told, state))
        REX::INFO("hand: has {} out {} combat {} choosing {} weapon state {} key {:.2f} draw {:.2f} flight {:.1f}", has, out, (state & 4) != 0, collector.choosing, static_cast<int>(p->weaponState), was.key, was.draw, flight);
#endif
    // The key is let go first. With a message on the screen the game would miss that, and take no notice of the next long press.
    if (down) was.ask = true;
    if (out || gone || flight >= 0) was.ask = false;
    if ((was.ask && was.key > .15f) || (flight < 0 && gone && !p->IsInCombat())) was.ask = false, collector.open();
    if (std::exchange(collector.onward, false)) {
        // Drawn too soon, the game skips the movement and then never puts the weapon away again.
        was.draw = 4, was.next = .9f;
        if (!has) src::callScript("Again");
    }
    if (out) was.draw = -1;
    else if (has && !was.ask && !collector.choosing && flight < 0 && was.draw > 0 && ((was.draw -= dt), (was.next -= dt) <= 0)) {
        was.next = 1;               // right after the Pip-Boy the game may not listen yet
        p->DrawWeaponMagicHands(true);
    }
    was.late = out ? .5f : has ? was.late - dt : 0;
    was.has = has, was.out = out;
    return was.shown = out || was.ask || collector.choosing || flight >= 0 || was.late > 0 || was.draw > 0;
}

#ifdef SRC_DIAGNOSTICS
void record(RE::PlayerCharacter* p, float yaw, float dt);
int  frames{}, held{-1};         // camera frames seen, number of equipped items (-1 without a process)
bool gate[7]{};                  // what frame() saw last, in the order of its conditions
#endif

void frame() {
    const auto  now = Clock::now();
    const float dt = last == Clock::time_point{} ? 0 : std::chrono::duration<float>(now - last).count();
    last = now;
    auto* p = RE::PlayerCharacter::GetSingleton();
    auto* ui = RE::UI::GetSingleton();
    auto* cell = p ? p->GetParentCell() : nullptr;
    auto* body = p ? p->Get3D(false) : nullptr;
    const auto seated = p ? p->DoGetSitSleepState() : RE::SIT_SLEEP_STATE::kNormal;
#ifdef SRC_DIAGNOSTICS
    ++frames;
    if (p && ui) {
        auto* process = p->currentProcess ? p->currentProcess->middleHigh : nullptr;
        held = process ? static_cast<int>(process->equippedItems.size()) : -1;
        const bool now2[]{!loading, cell && body, !ui->GetMenuOpen("LoadingMenu"), !ui->GetMenuOpen("MainMenu"), !p->IsDead(false),
                          seated == RE::SIT_SLEEP_STATE::kNormal, equipped(p)};
        std::ranges::copy(now2, gate);
    }
#endif
    const bool world = !loading && cell && body && ui && !ui->GetMenuOpen("LoadingMenu") && !ui->GetMenuOpen("MainMenu") && !p->IsDead(false);
    const bool has = world && equipped(p), menu = ui && ui->GameIsPaused();
    if (!world) was = {};
    const bool on = world && wanted(p, has, menu, dt);
    if (world && !menu) hat(has, dt), music(on && seated == RE::SIT_SLEEP_STATE::kNormal, dt), collector.pour(dt);
    if (world && !menu) scene.comeDown(p, dt), gift(p, cell, dt);
    if (!on || seated != RE::SIT_SLEEP_STATE::kNormal || !show()) {
        if (ball.live || (node && node->parent)) hide();
        if (world && !menu && collector.answer(ball, dt)) {     // the script may still wait for something
            collector.clearPieces();
            collector.dressed = false;
        }
        return;
    }
    auto*      camera = RE::PlayerCamera::GetSingleton();
    const bool eyes = camera && camera->QCameraEquals(RE::CameraState::kFirstPerson);
    const float yaw = p->data.angle.z;
    const Ground ground{cell, p};
    // Bodies lie thicker on the ball than things, so it is held a little further away.
    static float room = 0;
    room += (collector.room() - room)*std::min(1.f, dt*3);
    auto place = eyes ? first : third;
    place.ahead += room;
    // The first ball of all comes from the sky. In a fight it comes at once, and the picture waits for a quieter time.
    if (!ball.live && flight < 0 && given() && given()->value < 2 && !p->IsInCombat() && !menu && src::callScript("Meet")) flight = 0, meeting = 0;
    ball.update(ground, vec(p->GetPosition()), yaw, place, dt);
    if (!menu && collector.answer(ball, dt)) {
        flight = 0, launched = ball.centre;
        src::callScript("Ring", 0);
        skip = false;
        if (scene.asked()) {
            if (!scene.sky) scene.sky = load("ScrapRoll\\Collector\\Sky.nif");
            if (!scene.star) scene.star = load("ScrapRoll\\Collector\\Star.nif");
            scene.start(ball.feet, yaw);
        }
    }
    if (flight >= 0) {
        if (!menu) (meeting >= 0 ? meeting : flight) += dt;
        if (meeting >= 0) {
            launched = ball.centre;
            if (scene.asked()) {
                meeting = -1, skip = false;
                if (!scene.sky) scene.sky = load("ScrapRoll\\Collector\\Sky.nif");
                if (!scene.star) scene.star = load("ScrapRoll\\Collector\\Star.nif");
                scene.start(ball.feet, yaw, true);
                if (!scene.on()) flight = airborne + 1;
            } else if (given()->value >= 3 || meeting > 9) meeting = -1, flight = airborne + 1, scene.first = true;
        }
        ball.spin = (src::Quat::turn(src::right(yaw), -dt*(4 + 9*std::min(flight, .5f)))*ball.spin).unit();
        if (scene.on()) {
            if (!menu) {
                solid(scene.sky.get());
                solid(scene.star.get());
                static float before{};
                const float  now = scene.stage();
                for (int i = 1; const float at : {scene.plan.thumb - .15f, scene.first ? src::Scene::letGo : scene.plan.born - 2.2f, scene.plan.born}) {
                    if (before < at && now >= at) src::callScript("Ring", scene.first && i == 2 ? 0 : i);
                    ++i;
                }
                before = now;
                if (!scene.frame(p, node.get(), collector.pieces, std::min(dt, .1f), skip)) {
                    scene.stop();
                    flight = airborne + 1;
                }
            }
        }
        if (!scene.on() && flight > airborne) {            // the next ball grows out of the ground
            flight = -1, grown = 0;
            if (given() && given()->value >= 2 && std::exchange(scene.first, false)) falling = 0, grown = 1;
            collector.clearPieces();
            collector.dressed = false;
        }
    } else if (falling >= 0) {
        if (!menu && (falling += dt) > .8f) falling = -1;
    } else if (!menu) grown = std::min(1.f, grown + dt*2.5f);
    pose();
    if (has) {
        emptyHand(node->parent);
        if (auto* own = p->Get3D(true); own && own->IsNode()) emptyHand(own->IsNode());
    }
    crowd(node->parent, vec(p->GetPosition()));
    if (crowded && p->GetAlpha() < 1) p->SetAlpha(1);       // the model would be gone with the next picture
#ifdef SRC_DIAGNOSTICS
    crowded = crowded && !filming;
#endif
    if (eyes || crowded) {
        hollowOut(node->parent, crowded);
        arms.release();
    } else {
        fill();
        const bool busy = !was.out || flight >= 0 || falling >= 0 || grown < 1 || p->meleeAttackState || p->wantBlocking || p->staggered || p->inSyncAnim || p->knockState;
        arms.update(node->parent, ball.centre, ball.centre - ball.before, ball.radius, ball.feet, !busy, !camera || !camera->QCameraEquals(RE::CameraState::k3rdPerson), dt);
    }
    if (flight < 0 && falling < 0) collector.update(ball, node.get(), p, [&](src::Vec a, src::Vec b) {
        const auto hit = ground.ray(a, b);
        return !hit || *hit > .97f;
    }, menu, dt);
    cost = std::chrono::duration<float, std::milli>(Clock::now() - now).count();
#ifdef SRC_DIAGNOSTICS
    record(p, yaw, dt);
#endif
}

// The game calls the camera's own update directly, so replacing that entry of its table does nothing. Inside it the
// current camera state is updated through the state's table, once a frame, whichever state is on. We take those entries
// from the live states, so no game version needs an address for this.
using State_t = void (*)(RE::TESCameraState*, RE::BSTSmartPointer<RE::TESCameraState>&);
constexpr std::size_t stateUpdate = 0x0B;
struct Entry {
    std::uintptr_t table;
    State_t        original;
};
std::vector<Entry> entries;
std::uintptr_t     tableOf(const RE::TESCameraState* state) { return *reinterpret_cast<const std::uintptr_t*>(state); }

#ifdef SRC_DIAGNOSTICS
// For filming only. The game's free camera takes the movement keys away from the player, so the third-person camera is put
// somewhere else after the game has placed it. 1: beside the ball and along with it (right, ahead, up, look higher).
// 2: fixed in the world (x, y, z, look higher), turning with the ball. 3: as 1, but round the head of the player.
struct Film {
    int   kind{};
    bool  watch{};
    float v[4]{}, yaw{};
    void drive(const RE::TESCameraState* s, const RE::PlayerCharacter* p) {
        auto* c = RE::PlayerCamera::GetSingleton();
        if (!kind || scene.on() || (!ball.live && std::abs(kind) != 3) || s->id != RE::CameraState::k3rdPerson || !c || !c->cameraRoot) return;
        const float want = p->data.angle.z;
        yaw = kind < 0 ? want : yaw + src::wrap(want - yaw)*.06f;
        kind = std::abs(kind);
        const Vec at = kind == 3 ? src::Scene::from(p->data.location) + src::Z*118 : ball.centre;
        const Vec eye = kind != 2 ? at + src::right(yaw)*v[0] + src::ahead(yaw)*v[1] + src::Z*v[2] : Vec{v[0], v[1], v[2]};
        Vec y = at + src::Z*v[3] - eye;
        y = y*(1/std::max(1.f, y.len()));
        Vec x = y.cross(src::Z);
        x = x*(1/std::max(.01f, x.len()));
        src::Scene::put(c->cameraRoot.get(), eye, {x, y, x.cross(y)}, 1);
    }
} film;
#endif

void onState(RE::TESCameraState* state, RE::BSTSmartPointer<RE::TESCameraState>& next) {
    const auto table = tableOf(state);
    scene.drive(state);
    for (const auto& e : entries)
        if (e.table == table) {
            e.original(state, next);
            break;
        }
    // The player has moved by now and the picture has not been drawn, so both are seen at the same moment.
    if (auto* p = RE::PlayerCharacter::GetSingleton(); p && !loading) scene.lift(p);
    frame();
#ifdef SRC_DIAGNOSTICS
    if (const auto* p = RE::PlayerCharacter::GetSingleton(); p && !loading) {
        static std::uint32_t seen{};
        ++seen;
        if (const auto* c = RE::PlayerCamera::GetSingleton(); film.watch && c && c->cameraRoot) {       // what the game did with the player since the last picture
            std::string line;
            const auto  at = p->data.location;
            for (const RE::NiAVObject* o = ball.live ? node.get() : nullptr; o; o = o->parent) {
                auto* f = const_cast<RE::NiAVObject*>(o)->IsFadeNode();
                const auto& b = o->worldBound;
                line += std::format(" | {} {:X} fade {:.2f} near {:.0f} bound {:.0f} {:.0f} {:.0f} r {:.0f}", o->name.c_str(), o->flags.flags, f ? f->currentFade : -1, f ? std::sqrt(f->nearDistSqr) : -1,
                    b.center.x - at.x, b.center.y - at.y, b.center.z - at.z, b.fRadius);
                if (o == p->Get3D(false)) break;
            }
            const auto& e = c->cameraRoot->world.translate;
            REX::INFO("watch {} at {:.0f} {:.0f} eye {:.0f} {:.0f} {:.0f} alpha {:.2f} state {}{}", seen, at.x, at.y, e.x - at.x, e.y - at.y, e.z - at.z, const_cast<RE::PlayerCharacter*>(p)->GetAlpha(), static_cast<int>(state->id.get()), line);
        }
        film.drive(state, p);
    }
#endif
}
// A tap of the reload key opens the hold. The weapon has nothing to reload.
struct Keys final : RE::BSInputEventUser {
    bool ShouldHandleEvent(const RE::InputEvent* e) override {
        const auto* b = e ? e->As<RE::ButtonEvent>() : nullptr;
        if (!b) return false;
        // Space, E, Enter and the pad's A and B end the picture.
        if (scene.t > .6f && b->QPressed() && b->heldDownSecs == 0)
            for (const int k : {0x20, 0x45, 0x0D, 0x1000, 0x2000, 0x11000, 0x12000}) skip |= static_cast<int>(b->idCode) == k;
#ifdef SRC_DIAGNOSTICS
        if (scene.on()) REX::INFO("during the picture: {} {} {:.2f} {:.2f}", b->strUserEvent.c_str(), b->idCode, b->value, b->heldDownSecs);
#endif
        const std::string_view name{b->strUserEvent.c_str()};
        if (name != "ReadyWeapon" && name != "Reload") return false;
#ifdef SRC_DIAGNOSTICS
        REX::INFO("key {} {} {} {:.2f}", name, b->idCode, b->value, b->heldDownSecs);
#endif
        if (b->QPressed() && b->heldDownSecs > .3f) was.key = 0;
        return false;           // never in the way of what the key does otherwise
    }
};
void listen() {
    static Keys* keys{};
    auto* controls = RE::MenuControls::GetSingleton();
    if (keys || !controls) return;
    keys = new Keys;
    controls->RegisterHandler(keys);
}

void hook() {
    auto* camera = RE::PlayerCamera::GetSingleton();
    if (!camera || !entries.empty()) return;
    std::vector<std::uintptr_t> tables;
    for (auto& state : camera->cameraStates)
        if (state && std::ranges::find(tables, tableOf(state.get())) == tables.end()) tables.push_back(tableOf(state.get()));
    // Every original is known before the first entry is replaced.
    for (const auto t : tables) entries.push_back({t, *reinterpret_cast<State_t*>(t + sizeof(void*)*stateUpdate)});
    for (const auto t : tables) REL::Relocation<std::uintptr_t>{t}.write_vfunc(stateUpdate, onState);
    REX::INFO("following through {} camera states", entries.size());
}

void onMessage(F4SE::MessagingInterface::Message* m) {
    using M = F4SE::MessagingInterface;
    switch (m->type) {
    case M::kGameDataReady: {
        auto* data = RE::TESDataHandler::GetSingleton();
        weapon = data ? data->LookupForm(weaponID, plugin) : nullptr;
        if (!weapon) {
            REX::WARN("{} is not active, nothing to do", plugin);
            return;
        }
        collector.ready(data, plugin);
        if (auto* f = data->LookupForm(0x858, plugin); f) scene.state = f->As<RE::TESGlobal>();
        if (auto* f = data->LookupForm(0x854, plugin); f) scene.keeper = f->As<RE::Actor>();
        for (int i = 0; i < 2; ++i)
            if (auto* f = data->LookupForm(0x856 + i, plugin); f) scene.lamp[i] = f->As<RE::TESObjectREFR>();
        collector.trader = scene.keeper;
        for (auto& s : skins)
            if (auto* f = data->LookupForm(s.id, plugin); f) s.key = f->As<RE::BGSKeyword>();
        hook();
        listen();
        loading = false;
        REX::INFO("hold {}, {} kinds of things listed", collector.hold != nullptr, collector.listed.size());
        REX::INFO("ready, weapon {:08X}", weapon->GetFormID());
        break;
    }
    case M::kPreLoadGame:
        loading = true;
        hide();
        scene.forget();
        collector.reset();
        break;
    case M::kNewGame:
    case M::kPostLoadGame:
        hide();
        {
            const bool during = scene.present();
            REX::INFO("loaded, the picture was on: {} {}", scene.asked(), during);
            scene.forget();
            scene.stranded = during, scene.waiting = 0;
        }
        if (weapon) src::callScript("Clear");
        collector.reset();
        dressedAs = playing = -1;
        if (weapon) {
            hook();
            listen();
        }
        loading = false;
        break;
    default: break;
    }
}

// F4SE keeps this beside the save: what the scrap in the hold was before.
constexpr std::uint32_t looksRecord = 'LOOK';
void onSave(const F4SE::SerializationInterface* f) {
    const auto n = static_cast<std::uint32_t>(collector.looks.size());
    if (!n || !f->OpenRecord(looksRecord, 1)) return;
    f->WriteRecordData(n);
    for (const auto id : collector.looks) f->WriteRecordData(id);
}
void onLoad(const F4SE::SerializationInterface* f) {
    collector.looks.clear();
    for (std::uint32_t type, version, length; f->GetNextRecordInfo(type, version, length);) {
        if (type != looksRecord || version != 1) continue;
        std::uint32_t n{};
        f->ReadRecordData(n);
        for (std::uint32_t id{}; n-- && f->ReadRecordData(id);)
            if (const auto now = f->ResolveFormID(id)) collector.looks.push_back(*now);
    }
}
void onRevert(const F4SE::SerializationInterface*) { collector.looks.clear(); }

#ifdef SRC_DIAGNOSTICS
struct Sample {
    float dt, cost, yaw;
    Vec   feet, body, target, drawn, contact, mark;
    bool  eyes;
    float slope, hit, arms, left, right;
};
std::vector<Sample>        samples;
std::vector<std::uint32_t> watch, touched;
std::vector<float>         nearest;         // smallest gap to each watched thing
int                        laterMoves{}, tasks{};
Vec                        lastBody{};
std::string                answer;

void record(RE::PlayerCharacter* p, float yaw, float dt) {
    static const RE::BSFixedString name{"SRCMark"};
    auto* mark = node->GetObjectByName(name);
    auto* camera = RE::PlayerCamera::GetSingleton();
    // "drawn" and "mark" come back from the scene, not from the follower's own numbers.
    const Sample s{dt, cost, yaw, vec(p->GetPosition()), vec(p->Get3D(false)->world.translate), ball.target,
                   vec(node->world.translate), ball.centre, mark ? vec(mark->world.translate) : Vec{},
                   camera && camera->QCameraEquals(RE::CameraState::kFirstPerson), ball.slope, ball.hit,
                   arms.weight, arms.side[0].gap, arms.side[1].gap};
    lastBody = s.body;
    if (samples.size() < 20000) samples.push_back(s);
    nearest.resize(watch.size(), 1e6f);
    for (std::size_t i = 0; i < watch.size(); ++i) {
        const auto id = watch[i];
        auto* form = RE::TESForm::GetFormByID(id);
        auto* ref = form && form->IsReference() ? static_cast<RE::TESObjectREFR*>(form) : nullptr;
        auto* shape = ref ? ref->Get3D() : nullptr;
        if (shape) nearest[i] = std::min(nearest[i], ball.gap(vec(shape->worldBound.center), shape->worldBound.fRadius*.5f));
        if (shape && ball.touches(vec(shape->worldBound.center), shape->worldBound.fRadius*.5f) &&
            std::ranges::find(touched, id) == touched.end())
            touched.push_back(id);
    }
}
// Runs at another point of the frame. If the body moved after we placed the ball, the picture would show a gap.
void task() {
    auto* p = RE::PlayerCharacter::GetSingleton();
    auto* body = p ? p->Get3D(false) : nullptr;
    if (!ball.live || !body) return;
    ++tasks;
    laterMoves += (vec(body->world.translate) - lastBody).len() > .01f;
}
std::string list(Vec v) { return std::format("[{:.3f},{:.3f},{:.3f}]", v.x, v.y, v.z); }
#endif
}

#ifdef SRC_DIAGNOSTICS
// Test builds only. {"do":"clear"|"read"|"state","watch":["0x…"],"third":[a,s],"first":[a,s]} as plain text search.
extern "C" __declspec(dllexport) const char* ScrapRollCollector_TestV1(const char* params) noexcept {
    try {
        const std::string in = params ? params : "";
        const auto pair = [&](const char* key, src::Place& out) {
            const auto at = in.find(key);
            if (at != std::string::npos) (void)sscanf_s(in.c_str() + in.find('[', at), "[%f,%f", &out.ahead, &out.side);
        };
        pair("\"third\"", third);
        pair("\"first\"", first);
        if (in.find("clear") != std::string::npos) {
            samples.clear();
            touched.clear();
            laterMoves = tasks = 0;
        }
        if (in.find("\"watch\"") != std::string::npos) {
            watch.clear();
            nearest.clear();
            for (auto at = in.find("0x"); at != std::string::npos; at = in.find("0x", at + 2))
                watch.push_back(std::stoul(in.substr(at + 2, 8), nullptr, 16));
        }
        if (src::Place s{src::Scene::up, src::Scene::still}; in.find("\"stage\"") != std::string::npos) pair("\"stage\"", s), src::Scene::up = s.ahead, src::Scene::still = s.side;
        auto* parent = node ? node->parent : nullptr;
        int   copies = 0;
        if (parent)
            for (auto& child : parent->children) copies += child && child->name == node->name;
        std::string gates;
        for (const bool g : gate) gates += g ? '1' : '0';
        answer = std::format("{{\"frames\":{},\"held\":{},\"gates\":\"{}\",\"live\":{},\"drawn\":{},\"missing\":{},\"weapon\":{},\"copies\":{},\"rolled\":{:.2f},\"tasks\":{},\"laterMoves\":{},\"count\":{},\"root\":{},\"touched\":[",
            frames, held, gates, ball.live, parent != nullptr, missing, weapon ? weapon->GetFormID() : 0, copies, ball.rolled, tasks, laterMoves,
            samples.size(), list(parent ? vec(parent->world.translate) : Vec{}));
        for (std::size_t i = 0; i < touched.size(); ++i) answer += std::format("{}{}", i ? "," : "", touched[i]);
        answer += "],\"gaps\":[";
        for (std::size_t i = 0; i < nearest.size(); ++i) answer += std::format("{}{:.1f}", i ? "," : "", nearest[i]);
        answer += "]";
        const auto& h = arms.side;
        if (auto* p = RE::PlayerCharacter::GetSingleton())
            answer += std::format(",\"busy\":[{},{},{},{},{}],\"grown\":{:.2f},\"off\":{:.1f}", static_cast<int>(p->meleeAttackState), static_cast<int>(p->wantBlocking),
                static_cast<int>(p->staggered), static_cast<int>(p->inSyncAnim), static_cast<int>(p->knockState), grown, std::hypot(ball.centre.x - ball.feet.x, ball.centre.y - ball.feet.y));
        {
            auto* body3d = scene.keeper ? scene.keeper->Get3D(false) : nullptr;
            auto* c = RE::PlayerCamera::GetSingleton();
            const auto cam = c && c->cameraRoot ? c->cameraRoot->world : RE::NiTransform{};
            answer += std::format(",\"scene\":{{\"t\":{:.2f},\"state\":{},\"camera\":{},\"at\":{},\"facing\":{},\"eye\":{},\"keeper\":{},\"his3d\":{}}}", scene.t, scene.state ? scene.state->value : -1,
                c && c->currentState ? static_cast<int>(c->currentState->id.underlying()) : -1, list(vec(cam.translate)), list({cam.rotate[1][0], cam.rotate[1][1], cam.rotate[1][2]}), list(scene.eye),
                list(scene.keeper ? vec(scene.keeper->GetPosition()) : Vec{}), list(body3d ? vec(body3d->world.translate) : Vec{}));
        }
        answer += std::format(",\"culling\":{}", src::PreCulling::it().get ? static_cast<int>(src::PreCulling::it().get()) : -1);
        answer += ",\"lights\":[";
        for (auto* lamp : scene.lamp) {
            const auto* one = src::Scene::shining(lamp);
            const auto* in = one ? one->light.get() : nullptr;
            answer += std::format("{}[{},{},{:.2f},{:.2f},{},{:.2f},{},{},{:.0f},{:.1f},{},{},{}]", lamp == scene.lamp[0] ? "" : ",", lamp != nullptr, one != nullptr, one ? one->currentFade : -1, one ? one->luminance : -1,
                one ? one->associationCount : 0, in ? in->dimmer : -1, in ? list(vec(in->world.translate)) : "[]",
                one ? one->cullResult : 0u, in ? in->radius.x : -1, in ? in->diff.r : -1, one ? one->rooms.size() : 0u, one && one->portalGraph != nullptr, one && one->portalStrict);
        }
        answer += "]";
        answer += std::format(",\"face\":{}", list({scene.seen[0], scene.seen[1], scene.seen[2]}));
        answer += ",\"nodes\":[";
        {
            auto* him = scene.keeper ? scene.keeper->Get3D(false) : nullptr;
            RE::NiAVObject* list4[]{parent, node.get(), scene.sky.get(), him};
            for (int i = 0; i < 4; ++i) {
                auto* n = list4[i];
                auto* f = n ? n->IsFadeNode() : nullptr;
                answer += std::format("{}[\"{:X}\",{:.2f},{:.0f},{:.0f},{:.0f},{:.2f},{:.0f}]", i ? "," : "", n ? n->flags.flags : 0, f ? f->currentFade : -1, f ? std::sqrt(f->nearDistSqr) : -1, f ? std::sqrt(f->farDistSqr) : -1,
                    n ? n->worldBound.center.z : 0, n ? n->local.scale : 0, n ? n->worldBound.fRadius : 0);
            }
        }
        answer += "]";
        answer += std::format(",\"emptied\":{},\"robbed\":{},\"rare\":[{},{}],\"inside\":[", collector.emptied, collector.robbed, collector.rare(), collector.legends(RE::PlayerCharacter::GetSingleton()));
        for (bool comma = false; const auto id : watch) {          // for boxes: how many things lie in them, and whether they are locked
            auto* r = RE::TESForm::GetFormByID<RE::TESObjectREFR>(id);
            int   n = 0;
            if (r && r->inventoryList)
                for (auto& item : r->inventoryList->data) n += static_cast<int>(item.GetCount());
            const auto* lock = r ? r->GetLock() : nullptr;
            answer += std::format("{}[{},{}]", comma ? "," : "", n, lock && (lock->flags & 1) ? 1 : 0);
            comma = true;
        }
        answer += "]";
        if (in.find("\"dress\"") != std::string::npos) collector.dressed = false;
        if (const auto at = in.find("\"hudway\":"); at != std::string::npos) src::Scene::hudway = std::atoi(in.c_str() + at + 9);
        if (const auto at = in.find("\"stage\":"); at != std::string::npos) collector.stage = in[at + 8] == '1';
        if (const auto at = in.find("\"eye\":\""); at != std::string::npos) {
            film = {};
            std::sscanf(in.c_str() + at + 7, "%d %f %f %f %f", &film.kind, &film.v[0], &film.v[1], &film.v[2], &film.v[3]);
            film.kind = -film.kind;         // the first frame takes the heading as it is
            filming = film.kind != 0;
        }
        if (in.find("\"watch\"") != std::string::npos) film.watch = !film.watch;
        if (const auto at = in.find("\"skin\":"); at != std::string::npos) forced = std::atoi(in.c_str() + at + 7);
        answer += std::format(",\"bodies\":[{},{},{},{}]", collector.load().size(), collector.carried.size(), collector.dropped.size(), collector.fetching.size());
        answer += std::format(",\"layer\":{:.1f}", collector.layer.mean());
        answer += std::format(",\"skin\":{},\"worth\":{},\"flight\":{:.2f},\"meeting\":{:.2f},\"falling\":{:.2f},\"choosing\":{},\"kept\":{},\"taken\":{},\"held_items\":{},\"pieces\":{},\"waiting\":{},\"near\":{},\"arms\":{:.2f},\"palms\":[{:.1f},{:.1f}],\"phase\":{:.2f},\"hat\":{},\"refused\":[",
            worn ? static_cast<int>(worn - skins) + 1 : 0, collector.worth().second, flight, meeting, falling, collector.choosing, collector.kept, collector.taken, collector.count(), collector.pieces.size(), collector.waiting.size(), collector.near.size(), arms.weight, h[0].gap, h[1].gap,
            arms.hands.phase, dressedAs);
        for (int i = 0; i < decltype(collector)::kWhys; ++i) answer += std::format("{}{}", i ? "," : "", collector.refused[i]);
        answer += "]";
        if (in.find("read") != std::string::npos) {
            answer += ",\"samples\":[";
            bool comma = false;
            for (const auto& s : samples) {
                answer += std::format("{}[{:.5f},{:.4f},{:.5f},{},{},{},{},{},{},{},{:.3f},{:.1f},{:.2f},{:.2f},{:.2f}]", comma ? "," : "", s.dt, s.cost, s.yaw,
                    list(s.feet), list(s.body), list(s.target), list(s.drawn), list(s.contact), list(s.mark), s.eyes ? 1 : 0, s.slope, s.hit, s.arms, s.left, s.right);
                comma = true;
            }
            answer += "]";
        }
        answer += "}";
        return answer.c_str();
    } catch (...) {
        return R"({"error":"test call failed"})";
    }
}
#endif

static bool supported(const F4SE::QueryInterface* f4se) {
    if (!f4se || f4se->IsEditor()) return false;
    const auto v = f4se->RuntimeVersion();
    return v == F4SE::RUNTIME_1_10_163 || v == F4SE::RUNTIME_1_10_984 || v == F4SE::RUNTIME_1_11_240;
}
// F4SE for 1.10.163 asks here and does not know the version data above.
F4SE_PLUGIN_QUERY(const F4SE::QueryInterface* f4se, F4SE::PluginInfo* info) {
    if (!info) return false;
    *info = {F4SE::PluginInfo::kVersion, F4SEPlugin_Version.pluginName, F4SEPlugin_Version.pluginVersion};
    return supported(f4se);
}
F4SE_PLUGIN_LOAD(const F4SE::LoadInterface* f4se) {
    if (!supported(f4se)) return false;
    F4SE::Init(f4se);
#ifdef SRC_DIAGNOSTICS
    REX::INFO("main thread {}", watchFaults([](const std::string& line) {
        REX::ERROR("{}", line);
        spdlog::default_logger()->flush();
    }));
#endif
#ifdef SRC_DIAGNOSTICS
    if (auto* tasks = F4SE::GetTaskInterface(); tasks && tasks->Version() >= 2) tasks->AddTaskPermanent(task);
#endif
    if (const auto* saves = F4SE::GetSerializationInterface()) {
        saves->SetUniqueID('SRCL');
        saves->SetSaveCallback(onSave);
        saves->SetLoadCallback(onLoad);
        saves->SetRevertCallback(onRevert);
    }
    return F4SE::GetMessagingInterface()->RegisterListener(onMessage);
}
