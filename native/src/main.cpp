// SPDX-License-Identifier: GPL-3.0-only
// Scrap Roll Collector: while the Scrap Roll weapon is equipped, one ball rolls along with the player.
// The ball is a picture in the scene, not a reference. It has no collision and is never saved. Movement, camera and
// controls are left alone. Built on CommonLibF4 (GPL-3.0 with its modding exception).
#include <F4SE/F4SE.h>
#include <RE/Fallout.h>
#include "follow.hpp"
#include <algorithm>
#include <chrono>
#include <format>
#include <string>
#include <vector>

F4SE_PLUGIN_VERSION = []() noexcept {
    F4SE::PluginVersionData v{};
    v.PluginVersion({0, 1, 0, 0});
    v.PluginName("ScrapRollCollector");
    v.AuthorName("Party1Noodle");
    v.UsesAddressLibrary(true);
    v.UsesAddressLibraryNG(true);
    v.IsLayoutDependent(true);
    v.IsLayoutDependentNG(true);
    v.CompatibleVersions({F4SE::RUNTIME_1_10_163, F4SE::RUNTIME_1_10_984, F4SE::RUNTIME_1_11_240});
    return v;
}();

namespace {
using Clock = std::chrono::steady_clock;
using src::Vec;
constexpr auto plugin = "ScrapRollCollector.esp";
constexpr auto model = "ScrapRoll\\Collector\\Ball.nif";
constexpr std::uint32_t weaponID = 0x801;

Vec           vec(const RE::NiPoint3& p) { return {p.x, p.y, p.z}; }
RE::NiPoint3  point(Vec p) { return {p.x, p.y, p.z}; }

// The ball keeps clear of the crosshair in first person, where a ball straight ahead would fill the lower half of the view.
src::Place third{96, 0}, first{92, -66};

src::Follower             ball{64};
RE::NiPointer<RE::NiNode> node;
RE::TESForm*              weapon{};
bool                      loading{true}, missing{};
Clock::time_point         last{};
float                     cost{};          // milliseconds spent on the last frame

struct Ground final : src::World {
    RE::TESObjectCELL* cell;
    explicit Ground(RE::TESObjectCELL* c) : cell(c) {}
    std::optional<float> ray(Vec a, Vec b) const {
        RE::bhkPickData pick;
        pick.SetStartEnd(point(a), point(b));
        pick.castQuery.m_filterData.m_collisionFilterInfo = static_cast<std::uint32_t>(RE::COL_LAYER::kLOS);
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
        if (e.item.object == weapon) return true;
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
void hollowOut(RE::NiNode* body) {
    if (hollow.get() != body) {
        fill();
        if (!body->GetAppCulled()) return;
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
void hide() {
    fill();
    if (node && node->parent) node->parent->DetachChild(node.get());
    ball.reset();
}
bool show() {
    // Inside the player's own body. A node hung anywhere above the bodies is placed but never drawn.
    auto* body = RE::PlayerCharacter::GetSingleton()->Get3D(false);
    auto* root = body ? body->IsNode() : nullptr;
    if (!root) return false;
    if (!node) {
        if (missing) return false;
        RE::BSModelDB::DBTraits::ArgsType how{};
        how.prepareAfterLoad = how.performProcess = how.loadTextures = true;
        how.createFadeNode = true;          // a model under a plain node is placed but never drawn
        RE::NiPointer<RE::NiNode> source;
        const auto result = RE::BSModelDB::Demand(model, &source, how);
        // The engine keeps the loaded model for itself and shows copies of it. So do we.
        auto* copy = source ? source->Clone() : nullptr;
        if (copy) node = RE::NiPointer<RE::NiNode>(copy->IsNode());
        if (result != RE::BSResource::ErrorCode::kNone || !node) {
            missing = true;
            node = nullptr;
            REX::ERROR("{} did not load ({})", model, static_cast<int>(result));
            return false;
        }
    }
    if (node->parent != root) {
        if (node->parent) node->parent->DetachChild(node.get());
        root->AttachChild(node.get(), true);
    }
    // What the game itself does to every node it puts into the world. Otherwise the model starts out faded.
    if (auto* fade = node->IsFadeNode()) {
        fade->currentFade = fade->currentDecalFade = fade->previousMaxA = 1;
        fade->flags.flags |= 1ull << 37;
    }
    return true;
}
void pose() {
    // The rows of the game's matrix are the node's own axes, given in the world.
    const Vec axis[]{ball.spin.apply({1, 0, 0}), ball.spin.apply({0, 1, 0}), ball.spin.apply({0, 0, 1})};
    const auto& up = node->parent->world;
    const Vec   row[]{{up.rotate[0][0], up.rotate[0][1], up.rotate[0][2]}, {up.rotate[1][0], up.rotate[1][1], up.rotate[1][2]},
                      {up.rotate[2][0], up.rotate[2][1], up.rotate[2][2]}};
    const Vec   way = ball.centre - vec(up.translate);
    for (int i = 0; i < 3; ++i)
        for (int k = 0; k < 3; ++k) node->local.rotate[i][k] = axis[i].dot(row[k]);
    node->local.translate = {way.dot(row[0]), way.dot(row[1]), way.dot(row[2])};
    node->local.scale = ball.radius/64;
    RE::NiUpdateData data{};
    node->Update(data);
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
    if (loading || !cell || !body || !ui || ui->GetMenuOpen("LoadingMenu") || ui->GetMenuOpen("MainMenu") ||
        p->IsDead(false) || seated != RE::SIT_SLEEP_STATE::kNormal || !equipped(p) || !show()) {
        if (ball.live || (node && node->parent)) hide();
        return;
    }
    auto*      camera = RE::PlayerCamera::GetSingleton();
    const bool eyes = camera && camera->QCameraEquals(RE::CameraState::kFirstPerson);
    const float yaw = p->data.angle.z;
    ball.update(Ground{cell}, vec(p->GetPosition()), yaw, eyes ? first : third, dt);
    pose();
    if (eyes) hollowOut(node->parent);
    else fill();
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

void onState(RE::TESCameraState* state, RE::BSTSmartPointer<RE::TESCameraState>& next) {
    const auto table = tableOf(state);
    for (const auto& e : entries)
        if (e.table == table) {
            e.original(state, next);
            break;
        }
    // The player has moved by now and the picture has not been drawn, so both are seen at the same moment.
    frame();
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
        hook();
        loading = false;
        REX::INFO("ready, weapon {:08X}", weapon->GetFormID());
        break;
    }
    case M::kPreLoadGame:
        loading = true;
        hide();
        break;
    case M::kNewGame:
    case M::kPostLoadGame:
        hide();
        if (weapon) hook();
        loading = false;
        break;
    default: break;
    }
}

#ifdef SRC_DIAGNOSTICS
struct Sample {
    float dt, cost, yaw;
    Vec   feet, body, target, drawn, contact, mark;
    bool  eyes;
    float slope, hit;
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
                   camera && camera->QCameraEquals(RE::CameraState::kFirstPerson), ball.slope, ball.hit};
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
        if (in.find("read") != std::string::npos) {
            answer += ",\"samples\":[";
            bool comma = false;
            for (const auto& s : samples) {
                answer += std::format("{}[{:.5f},{:.4f},{:.5f},{},{},{},{},{},{},{},{:.3f},{:.1f}]", comma ? "," : "", s.dt, s.cost, s.yaw,
                    list(s.feet), list(s.body), list(s.target), list(s.drawn), list(s.contact), list(s.mark), s.eyes ? 1 : 0, s.slope, s.hit);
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
    if (auto* tasks = F4SE::GetTaskInterface(); tasks && tasks->Version() >= 2) tasks->AddTaskPermanent(task);      // not in 0.6.23
#endif
    return F4SE::GetMessagingInterface()->RegisterListener(onMessage);
}
