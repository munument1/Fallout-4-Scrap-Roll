// SPDX-License-Identifier: GPL-3.0-only
// The launch as a short picture: the ball goes up, the Star Keeper high above is pleased with it, and it becomes a star.
// The script fetches him and the lights and sends them away again. Here are the camera, the sky, his arm and the clock.
#pragma once
#include "arms.hpp"
#include "collect.hpp"
#include <algorithm>
#include <cstring>
#include <utility>

namespace src {
// In many rooms the game knows beforehand what can be seen from where. High above them that is nothing, and then neither he
// nor the sky is drawn. The console command "TogglePreCulling" switches this. Its code holds the two functions we need, one
// that asks and one that sets, so no game version needs an address for them. If the code looks different, nothing is done.
struct PreCulling {
    bool (*get)(){};
    void (*set)(bool){};
    PreCulling() {
        const auto* command = RE::SCRIPT_FUNCTION::LocateConsoleCommand("TogglePreCulling");
        const auto* c = command ? reinterpret_cast<const std::uint8_t*>(command->executeFunction) : nullptr;
        // sub rsp,28h | call get | test al,al | sete cl | call set | call get
        constexpr std::uint8_t start[]{0x48, 0x83, 0xEC, 0x28, 0xE8}, middle[]{0x84, 0xC0, 0x0F, 0x94, 0xC1, 0xE8};
        if (c && std::equal(std::begin(start), std::end(start), c) && std::equal(std::begin(middle), std::end(middle), c + 9) && c[19] == 0xE8 && target(c + 4) == target(c + 19)) {
            get = reinterpret_cast<bool (*)()>(target(c + 4));
            set = reinterpret_cast<void (*)(bool)>(target(c + 14));
        } else REX::WARN("the switch for pre-culling was not found");
    }
    static std::uintptr_t target(const std::uint8_t* call) {
        std::int32_t way;
        std::memcpy(&way, call + 1, sizeof way);
        return reinterpret_cast<std::uintptr_t>(call) + 5 + way;
    }
    static const PreCulling& it() {
        static const PreCulling one;
        return one;
    }
};

struct Scene {
    static constexpr float ground = 1.7f;                                   // seconds until the cut to the sky
    struct Plan {
        float over;                                                         // the end, and the rest counts on the stage
        float laugh, thumb, rest, gather, born;
    };
    static constexpr Plan launch{9.6f, .9f, 3.0f, 5.6f, 5.2f, 6.3f};        // the ball goes up and a star is born
    static constexpr Plan arrival{7.8f, .8f, 3.0f, 5.0f, 99, 2.3f};         // the other way round: the star becomes the first ball
    static constexpr float letGo = 5.2f;                                    // and he lets it fall
#ifdef SRC_DIAGNOSTICS
    static inline int   hudway{};
    static inline float up = 2500, still = -1;                              // the test moves the stage and stops the clock
#else
    static constexpr float up = 2500, still = -1;                           // the same height as in the script. Much higher, and the game draws nothing of the player any more
#endif
    float  t{-1};
    Plan   plan{launch};
    bool   first{};                     // the arrival
    Vec    origin{}, dir{0, 1, 0}, eye{}, look{}, eye0{};
    float  pitch{}, turn{}, health{};
    Arms   limbs;
    RE::TESGlobal* state{};
    RE::Actor*     keeper{};
    RE::TESObjectREFR* lamp[2]{};
    RE::BSLight* lit[2]{};                    // only compared, never looked into
    RE::NiPointer<RE::NiNode> sky, star;
    std::vector<std::pair<RE::NiPointer<RE::NiAVObject>, RE::NiTransform>> load;
    std::vector<std::pair<RE::NiPointer<RE::NiAVObject>, RE::NiTransform>> pose;
    bool  blind{};                      // the game's own list of what can be seen is switched off
    bool  camera{}, hidden{}, stranded{};
    float waiting{5};                   // seconds since a load
#ifdef SRC_DIAGNOSTICS
    float seen[3]{};
#endif

    bool on() const { return t >= 0; }
    bool aloft() const { return t >= ground; }
    float stage() const { return t - ground; }
    bool asked() const { return state && state->value == 1; }

    static float step(float a, float b, float x) {
        x = std::clamp((x - a)/(b - a), 0.f, 1.f);
        return x*x*(3 - 2*x);
    }
    static Vec from(const RE::NiPoint3& p) { return {p.x, p.y, p.z}; }
    static void hud(bool show) {
        static const RE::BSFixedString name{"HUDMenu"};
        auto* ui = RE::UI::GetSingleton();
        const auto menu = ui ? ui->GetMenu(name) : nullptr;
        if (menu && menu->uiMovie) menu->uiMovie->SetVisible(show);
    }

    void start(Vec feet, float yaw, bool arriving = false) {
        auto* c = RE::PlayerCamera::GetSingleton();
        if (!c || !c->cameraRoot || c->QCameraEquals(RE::CameraState::kFree)) return stop();       // somebody else's free camera
        *this = Scene{.state = state, .keeper = keeper, .lamp = {lamp[0], lamp[1]}, .sky = sky, .star = star};
        t = 0;
        first = arriving;
        plan = first ? arrival : launch;
        dir = ahead(yaw);
        origin = feet + Z*up;
        eye0 = from(c->cameraRoot->world.translate);
        c->ToggleFreeCameraMode(false);
        camera = true;
#ifdef SRC_DIAGNOSTICS
        if (hudway == 1) return;
#endif
        hud(false);
        hidden = true;
    }
    static RE::BSLight* shining(const RE::TESObjectREFR* lamp) {
        const auto* extra = lamp && lamp->extraList ? lamp->extraList->GetByType<RE::ExtraLight>() : nullptr;
        return extra ? extra->lightdata.BSLight.get() : nullptr;
    }
    // In rooms with portals the game does not draw a light that was switched on far above them. So the script switches both on
    // beside the player, and here only what they shine from goes up to the stage. A light also shines only on what has been
    // tied to it, by where things stand. The game believes him to be on the ground, so he and the ball are tied to them here.
    void light(RE::NiNode* ballNode) {
        auto* him = keeper ? keeper->Get3D(false) : nullptr;
        const Vec right = dir.cross(Z), at[]{origin + dir*170 + right*110 + Z*210, origin + dir*120 - right*90 + Z*90};
        for (int i = 0; i < 2; ++i) {
            auto* one = shining(lamp[i]);
            if (!one || !one->light || !him) continue;
            one->light->world.translate = {at[i].x, at[i].y, at[i].z};
            if (lit[i] == one) continue;
            for (RE::NiAVObject* o : {him, static_cast<RE::NiAVObject*>(ballNode)})
                if (auto* fade = o ? o->IsFadeNode() : nullptr) one->AddFadeNode(fade);
            lit[i] = one;
        }
    }
    void see(bool everything) {
        const auto& list = PreCulling::it();
        if (!list.set || everything == blind || (everything && !list.get())) return;       // somebody has switched it off already
        list.set(!everything);
        blind = everything;
    }
    // Always safe to call. Everything that start and the frames changed goes back.
    void stop() {
        if (camera)
            if (auto* c = RE::PlayerCamera::GetSingleton(); c && c->QCameraEquals(RE::CameraState::kFree)) c->ToggleFreeCameraMode(false);
        if (hidden) hud(true);
        camera = hidden = false;
        for (auto* n : {&sky, &star})
            if (*n && (*n)->parent) (*n)->parent->DetachChild(n->get());
        limbs.release();
        load.clear();
        pose.clear();
        lit[0] = lit[1] = nullptr;
        see(false);
        if (t >= 0 || asked())
            if (state) state->value = 2;
        t = -1;
    }
    void forget() {                     // another game is being loaded, nothing of the old world may be touched
        if (hidden) hud(true);
        camera = hidden = false;
        sky = star = nullptr;
        limbs.release();
        load.clear();
        pose.clear();
        lit[0] = lit[1] = nullptr;
        see(false);
        t = -1;
        if (state) state->value = 0;
    }

    // A save made during the picture brings the free camera back with it, high up in the sky and with nobody to end it.
    // For some seconds after a load we look for that. Three signs, because the global may not be back yet when we are told.
    bool present() const { return asked() || (keeper && !(keeper->formFlags & 0x800)); }          // 0x800 is switched off
    void comeDown(const RE::PlayerCharacter* p, float dt) {
        if (waiting >= 5) return;
        waiting += dt;
        stranded |= present();
        auto* c = RE::PlayerCamera::GetSingleton();
        if (on() || !c || !c->QCameraEquals(RE::CameraState::kFree)) return;
        const Vec away = from(static_cast<RE::FreeCameraState*>(c->currentState.get())->translation) - from(p->GetPosition());
        if (!stranded && !(std::hypot(away.x, away.y) < 400 && std::abs(away.z - up) < 400)) return;       // somebody else's free camera
        c->ToggleFreeCameraMode(false);
        if (c->QCameraEquals(RE::CameraState::kFree)) c->SetState(c->cameraStates[RE::CameraState::k3rdPerson].get());
        REX::INFO("the camera came back down after a load, state {}, {:.0f} high", static_cast<int>(c->currentState->id.underlying()), away.z);
    }

    // Where the ball is and how big it looks. Next to him it is small, so he is a giant.
    Vec ball() const {
        const float s = stage();
        const Vec right = dir.cross(Z);
        if (first) {
            const float fall = std::max(0.f, s - letGo);
            return origin + dir*(64 + 22*fall) + right*40 + Z*(102 + 1.6f*std::sin(s*2.2f) + 30*fall - 190*fall*fall);
        }
        const float rise = step(0, 1.5f, s), leave = step(plan.gather, plan.born + .3f, s);
        return origin + dir*(64 - 8*leave) + right*(40 - 26*leave) + Z*(50 + 52*rise + 30*leave + 1.6f*std::sin(s*2.2f));
    }
    float size() const {
        const float s = stage() - plan.born;
        if (first) return .125f*step(0, .22f, s)*(1 + .35f*std::sin(std::clamp(s/.5f, 0.f, 1.f)*pi));
        return .125f*(1 - step(-.5f, 0, s));
    }

    void view() {
        const float s = stage();
        const Vec   right = dir.cross(Z);
        if (!aloft()) {
            eye = eye0;
            return;
        }
        const float near = step(0, 2.4f, s), last = first ? -.45f*step(letGo + .1f, letGo + .9f, s) : step(plan.gather + .2f, plan.over - ground, s);
        eye = origin + dir*(215 - 55*near) - right*(18 - 18*near) + Z*(70 + 6*near);
        look = origin + right*(6*(1 - near)) + Z*(108 + 8*near + 48*last);
    }
    void aim(Vec target) {
        const Vec w = target - eye;
        turn = std::atan2(w.x, w.y);
        pitch = -std::atan2(w.z, std::hypot(w.x, w.y));
    }
    // Before the game works out the free camera's own frame.
    void drive(RE::TESCameraState* s) const {
        if (!on() || !camera || s->id != RE::CameraState::kFree) return;
        auto* f = static_cast<RE::FreeCameraState*>(s);
        f->translation = {eye.x, eye.y, eye.z};
        f->rotation.x = pitch;
        f->rotation.y = turn;
    }

    static void put(RE::NiNode* n, Vec at, const Axes& a, float scale) {
        const auto& w = n->parent->world;
        const Axes  p = Arms::Bone::read(w.rotate);
        const Vec   row[]{a.x, a.y, a.z}, way = at - from(w.translate);
        for (int i = 0; i < 3; ++i) {
            n->local.rotate[i][0] = row[i].dot(p.x);
            n->local.rotate[i][1] = row[i].dot(p.y);
            n->local.rotate[i][2] = row[i].dot(p.z);
        }
        n->local.translate = {way.dot(p.x), way.dot(p.y), way.dot(p.z)};
        n->local.scale = scale/std::max(1e-3f, w.scale);
        RE::NiUpdateData data{};
        n->Update(data);
    }
    // He stands near the player, where the game can keep him on his feet. Only what is drawn of him is up on the stage.
    // Every frame, from the moment he has a body until the script has switched him off, or he would flash up beside the player.
    void lift(const RE::PlayerCharacter* p) {
        auto* body = keeper ? keeper->Get3D(false) : nullptr;
        auto* root = body ? body->IsNode() : nullptr;
        if (!root || !root->parent) return;
        const Axes facing{dir.cross(Z), dir, Z};
        put(root, on() ? origin : from(p->GetPosition()) + Z*up, facing, 1);
    }
    void thumbsUp(float w) {
        auto* body = keeper ? keeper->Get3D(false) : nullptr;
        auto* root = body ? body->IsNode() : nullptr;
        if (!root) return;
        limbs.find(root);
        bool stale = false;
        limbs.each([&](Arms::Bone& b) { stale |= b.begin(); });
        if (stale) {
            RE::NiUpdateData data{};
            root->Update(data);
        }
        // The picture may find him in the middle of a cough, with a hand before his face. So both arms hang down first.
        const Vec right = dir.cross(Z);
        for (int i = 0; i < 2; ++i) {
            auto& a = limbs.side[i];
            if (!a.complete()) continue;
            const Vec side = right*(i ? 1.f : -1.f);
            limbs.reach(a, i ? 1 : -1, a.upper.at() - Z*34 + side*7 + dir*3, Axes{dir*.12f - Z, side*.95f + dir*.3f, {}}.tidy(), side*.4f - dir*.9f, 1);
            for (int d = 0; d < 5; ++d)
                for (int k = d ? 0 : 1; k < 3; ++k)
                    if (auto& b = a.finger[d][k]; b) b.setLocal(Arms::finger(d ? .30f + .05f*d : .15f));
            a.hand.update();
        }
        auto& s = limbs.side[1];
        if (w < .01f || !s.complete()) return;
        // He faces the camera. His right hand comes forward at the height of his chest, knuckles to us, and the thumb goes up.
        const Vec at = s.upper.at();
        const float pop = 1 + .06f*std::sin(std::min(1.f, (stage() - plan.thumb)*2.2f)*pi);
        const Vec wrist = at + (dir*25 + right*3 - Z*4)*pop;
        const Axes hand = Axes{dir*.80f - right*.60f, dir*.60f + right*.80f, {}}.tidy();
        limbs.reach(s, 1, wrist, hand, right*.8f - Z*.8f, w);
        for (int d = 0; d < 5; ++d)
            for (int k = 0; k < 3; ++k) {
                auto& b = s.finger[d][k];
                if (!b) continue;
                constexpr float curl[]{1.25f, 1.65f, 1.05f};
                Axes to = d ? Arms::finger(curl[k]) : Arms::finger(-.08f);
                if (!d && !k) to = Axes{{.30f, -.12f, -.95f}, {-.70f, .29f, -.66f}, {}}.tidy();
                b.setLocal(b.local().mix(to, w));
            }
        s.hand.update();
    }
    // Left alone he looks around and turns away. So he keeps the pose he came with, and breathes, laughs and nods by our hand.
    void hold(RE::NiNode* root, float w, float laughing) {
        if (pose.empty()) {
            for (const char* name : {"COM", "Pelvis", "SPINE1", "SPINE2", "Chest", "Neck", "HEAD", "LArm_Collarbone", "LArm_UpperArm", "LArm_ForeArm1", "LArm_ForeArm2", "LArm_ForeArm3", "LArm_Hand",
                     "RArm_Collarbone", "RArm_UpperArm", "RArm_ForeArm1", "RArm_ForeArm2", "RArm_ForeArm3", "RArm_Hand", "LLeg_Thigh", "LLeg_Calf", "LLeg_Foot", "RLeg_Thigh", "RLeg_Calf", "RLeg_Foot"})
                if (auto* n = root->GetObjectByName(RE::BSFixedString(name)); n && n->parent) pose.emplace_back(RE::NiPointer<RE::NiAVObject>(n), n->local);
#ifdef SRC_DIAGNOSTICS
            if (hudway == 2)                     // as if he had been looking over his shoulder
                for (auto& [n, was] : pose)
                    if (const std::string_view name{n->name.c_str()}; name == "COM" || name == "Head" || name == "HEAD") {
                        Arms::Bone b{n};
                        b.setWorld(b.world().turned(Quat::turn(Z, .7f)));
                        was = n->local;
                    }
#endif
        }
        for (auto& [n, was] : pose) n->local = was;
        RE::NiUpdateData data{};
        root->Update(data);
#ifdef SRC_DIAGNOSTICS
        if (t - ground < .1f)
            for (auto& [n, was] : pose) {
                const Axes a = Arms::Bone::read(n->world.rotate);
                const Vec  r = dir.cross(Z);
                const std::string_view name{n->name.c_str()};
                if (name == "COM" || name == "Chest" || name == "HEAD" || name == "Head" || name == "Neck" || name == "LArm_UpperArm" || name == "RArm_UpperArm")
                    REX::INFO("he stands: {} x {:.2f} {:.2f} {:.2f} y {:.2f} {:.2f} {:.2f} z {:.2f} {:.2f} {:.2f} at {:.1f} {:.1f}", name, a.x.dot(r), a.x.dot(dir), a.x.z, a.y.dot(r), a.y.dot(dir), a.y.z, a.z.dot(r), a.z.dot(dir), a.z.z,
                        (from(n->world.translate) - origin).dot(r), (from(n->world.translate) - origin).dot(dir));
            }
#endif
        const float s = std::max(0.f, stage()), shake = std::sin(s*17);
        const Vec   right = dir.cross(Z);
        const auto  turn = [&](const char* name, Vec axis, float angle) {
            for (auto& [n, was] : pose)
                if (n->name == name) {
                    Arms::Bone b{n};
                    b.setWorld(b.world().turned(Quat::turn(axis, angle)));
                }
        };
        // He may have been looking to one side when he was fetched. Every part from the hips up to the head is turned back to
        // the front, one after the other. The second axis of these bones points out of the chest and the face.
        for (const char* name : {"COM", "SPINE1", "SPINE2", "Chest", "Neck", "HEAD"})
            for (auto& [n, was] : pose)
                if (n->name == name) {
                    const Vec front = Arms::Bone::read(n->world.rotate).y;
                    if (std::hypot(front.x, front.y) > .3f) turn(name, Z, std::atan2(front.x*dir.y - front.y*dir.x, front.x*dir.x + front.y*dir.y));
                }
        turn("SPINE2", right, .015f*std::sin(s*2.1f) + laughing*(.06f + .035f*shake));          // leans back
        turn("HEAD", right, laughing*(.12f + .05f*shake));
        turn("HEAD", dir, .11f*w);              // to one side, over the thumb
    }
    // The face has 54 numbers, in the order of the names in the game's own head: 17 and 40 are the two sides of the smile.
    void smile(float w, float laughing) {
        auto* process = keeper && keeper->currentProcess ? keeper->currentProcess->middleHigh : nullptr;
        auto* face = process ? process->faceAnimationData : nullptr;
        if (!face) return;
#ifdef SRC_DIAGNOSTICS
        seen[0] = face->finalExpression[17], seen[1] = face->emotionExpression[17], seen[2] = process->faceNodeSkinned ? process->faceNodeSkinned->faceGenFlags : -1.f;
#endif
        constexpr std::pair<int, float> parts[]{{17, 1.f}, {40, 1.f}, {4, .8f}, {27, .8f}, {8, .6f}, {31, .6f}, {10, .35f}, {33, .35f}, {21, .45f}, {44, .45f}};
        const auto put = [&](int i, float v) { face->finalExpression[i] = face->emotionExpression[i] = v; };
        for (const auto& [i, most] : parts) put(i, most*w);
        put(2, .07f*w + .32f*laughing);
        face->dirty = face->forceUpdate = true;
        // The game only moves the faces of people near the camera or talking. This asks for it once.
        if (auto* n = process->faceNodeSkinned) n->faceGenFlags |= 0x100;
    }
    // Somebody who is after the player and close, or a wound. A beast far away is no reason to stop.
    bool danger(RE::PlayerCharacter* p) {
        const auto* ids = RE::ActorValue::GetSingleton();
        const float now = ids && ids->health ? p->GetActorValue(*ids->health) : 0, before = std::exchange(health, now);
        if (now < before - .5f) return true;
        const auto* lists = p->IsInCombat() ? RE::ProcessLists::GetSingleton() : nullptr;
        if (!lists) return false;
        return std::ranges::any_of(lists->highActorHandles, [&](const auto& h) {
            const auto a = h.get();
            return a && a.get() != p && a->IsInCombat() && a->currentCombatTarget.get().get() == p && (from(a->GetPosition()) - from(p->GetPosition())).len() < 1200;
        });
    }
    // Returns false when it is over.
    bool frame(RE::PlayerCharacter* p, RE::NiNode* ballNode, const std::vector<RE::NiPointer<RE::NiAVObject>>& pieces, float dt, bool skip) {
        t = still >= 0 ? still : t + dt;
#ifdef SRC_DIAGNOSTICS
        origin.z = p->GetPosition().z + up;
#endif
        const bool free = RE::PlayerCamera::GetSingleton()->QCameraEquals(RE::CameraState::kFree);
        if (const char* why = t > plan.over ? "it is over" : skip ? "skipped" : danger(p) ? "danger" : !free ? "the camera was taken away" : nullptr) {
            REX::INFO("picture ended at {:.2f}: {}", t, why);
#ifdef SRC_DIAGNOSTICS
            auto* lists = RE::ProcessLists::GetSingleton();
            if (lists) for (auto& h : lists->highActorHandles)
                if (auto a = h.get(); a && (a->IsInCombat() || a.get() == keeper)) {
                    const auto foe = a->currentCombatTarget.get();
                    REX::INFO("  {:08X} {} fights {} {:08X}, {:.0f} away", a->GetFormID(), a->GetDisplayFullName(), a->IsInCombat(), foe ? foe->GetFormID() : 0, (from(a->GetPosition()) - from(p->GetPosition())).len());
                }
#endif
            return false;
        }
        view();
        const float lift = 1.45f*step(.1f, 1.5f, t);             // before the ball comes there is only the sky to look at
        aim(aloft() ? look : first ? eye + dir*(100*std::cos(lift)) + Z*(100*std::sin(lift)) : from(ballNode->world.translate));
        if (!aloft()) return true;
        see(true);
        light(ballNode);
        const float s = stage();
        auto* body = ballNode->parent;
        for (auto* n : {&sky, &star})
            if (*n && (*n)->parent != body) body->AttachChild(n->get(), true);
        const Axes facing{dir.cross(Z), dir, Z};
        if (sky) put(sky.get(), origin + Z*100, facing, 1);
        if (star) {
            const float born = plan.born, away = first ? 0 : step(born + 1.0f, plan.over - ground, s);
            const float grow = first ? step(.3f, 1.1f, s)*(1 + 1.3f*step(born - .3f, born, s))*(1 - step(born, born + .25f, s)) : step(born - .25f, born + .35f, s);
            const Quat  spin = Quat::turn(Z, 5*s*(1 - away));
            put(star.get(), ball() + Z*(30*away + 120*away*away) - dir*(60*away), facing.turned(spin), std::max(.002f, .17f*grow*(1 + .25f*std::sin(s*9)*(1 - away))));
        }
        const float giggle = step(plan.laugh, plan.laugh + .3f, s)*(1 - step(plan.thumb - .5f, plan.thumb, s)), raised = step(plan.thumb, plan.thumb + .45f, s)*(1 - step(plan.rest, plan.rest + .6f, s));
        if (auto* him = keeper ? keeper->Get3D(false) : nullptr; him && him->IsNode()) hold(him->IsNode(), raised, giggle);
        smile(step(.5f, 1.2f, s), giggle*(.6f + .4f*std::sin(s*17)));
        thumbsUp(raised);
        // The load lets go of the ball and circles in to where the star will be.
        if (s > plan.gather) {
            if (load.empty())
                for (auto& piece : pieces) load.emplace_back(piece, piece->local);
            const float apart = .72f/std::max<std::size_t>(60, load.size());       // the last one is in at the same time, however many there are
            for (std::size_t i = 0; i < load.size(); ++i) {
                const float q = step(plan.gather + apart*i, plan.gather + .55f + apart*i, s), out = std::sin(q*pi);
                auto&       n = load[i].first;
                const auto& l = load[i].second;
                const Vec   v = Quat::turn(Z, 3.5f*q).apply(from(l.translate))*((1 - q) + 1.1f*out);
                n->local.translate = {v.x, v.y, v.z};
                n->local.scale = l.scale*std::max(.02f, 1 - q);
            }
        }
        return true;
    }
};
}
