// SPDX-License-Identifier: GPL-3.0-only
// Lays the player's hands on the ball, after the game has posed the body and before it is drawn. Only the picture changes.
#pragma once
#include "reach.hpp"
#include <array>

namespace src {
struct Arms {
    // The game does not pose a body anew in every frame, in a menu for example. Then our own turn would be added again and again,
    // so a bone that still has the turn we gave it first gets the game's turn back.
    struct Bone {
        RE::NiPointer<RE::NiAVObject> node;
        RE::NiMatrix3 game{}, ours{};
        bool touched{};
        explicit operator bool() const { return node != nullptr; }
        bool begin() {              // true when the game did not pose this bone since
            if (!node) return false;
            const bool old = touched && same(node->local.rotate, ours);
            if (old) node->local.rotate = game;
            else game = node->local.rotate;
            touched = false;
            return old;
        }
        static bool same(const RE::NiMatrix3& a, const RE::NiMatrix3& b) {
            for (int i = 0; i < 3; ++i)
                for (int k = 0; k < 3; ++k)
                    if (a[i][k] != b[i][k]) return false;
            return true;
        }
        Vec  at() const { const auto& p = node->world.translate; return {p.x, p.y, p.z}; }
        static Axes read(const RE::NiMatrix3& m) {
            return {{m[0][0], m[0][1], m[0][2]}, {m[1][0], m[1][1], m[1][2]}, {m[2][0], m[2][1], m[2][2]}};
        }
        Axes world() const { return read(node->world.rotate); }
        Axes local() const { return read(node->local.rotate); }
        void setLocal(const Axes& a) {
            const Vec row[]{a.x, a.y, a.z};
            for (int i = 0; i < 3; ++i) {
                node->local.rotate[i][0] = row[i].x;
                node->local.rotate[i][1] = row[i].y;
                node->local.rotate[i][2] = row[i].z;
            }
            ours = node->local.rotate;
            touched = true;
        }
        void setWorld(const Axes& a) {
            const Axes p = read(node->parent->world.rotate);
            const auto in = [&](Vec v) { return Vec{v.dot(p.x), v.dot(p.y), v.dot(p.z)}; };
            setLocal({in(a.x), in(a.y), in(a.z)});
            update();
        }
        void update() {
            RE::NiUpdateData data{};
            data.flags = 0x200;         // downwards only, the bounds above are not touched
            node->Update(data);
        }
    };
    struct Side {
        Bone upper, fore[3], hand, finger[5][3];
        float gap{};                // from the palm to where it should be, for the measurements
        bool  complete() const { return upper && fore[0] && fore[1] && fore[2] && hand; }
    };
    RE::NiPointer<RE::NiNode> body;
    std::array<Side, 2> side;
    Bone  spine, neck;
    Hands hands;
    float weight{};

    void find(RE::NiNode* root) {
        if (body.get() == root) return;
        *this = Arms{};
        body = RE::NiPointer<RE::NiNode>(root);
        const auto get = [&](const std::string& name) {
            auto* n = root->GetObjectByName(RE::BSFixedString(name.c_str()));
            return Bone{RE::NiPointer<RE::NiAVObject>(n && n->parent ? n : nullptr)};
        };
        for (int i = 0; i < 2; ++i) {
            const std::string p = i ? "RArm_" : "LArm_";
            auto& s = side[i];
            s.upper = get(p + "UpperArm");
            s.hand = get(p + "Hand");
            for (int k = 0; k < 3; ++k) s.fore[k] = get(p + "ForeArm" + char('1' + k));
            for (int f = 0; f < 5; ++f)
                for (int k = 0; k < 3; ++k) s.finger[f][k] = get(p + "Finger" + char('1' + f) + char('1' + k));
        }
        spine = get("SPINE1");
        neck = get("Neck");
    }
    template <class F> void each(F f) {
        f(spine), f(neck);
        for (auto& s : side) {
            f(s.upper), f(s.hand);
            for (auto& b : s.fore) f(b);
            for (auto& d : s.finger) for (auto& b : d) f(b);
        }
    }
    void release() { *this = Arms{}; }

    static Axes finger(float bend, float spread = 0) {
        const Axes a{{std::cos(bend)*std::cos(spread), -std::sin(bend)*std::cos(spread), std::sin(spread)}, {std::sin(bend), std::cos(bend), 0}, {}};
        return a.tidy();
    }
    void lean(Vec right, float angle) {
        if (!spine || std::abs(angle) < 1e-3f) return;
        const Axes head = neck ? neck.world() : Axes{};
        spine.setWorld(spine.world().turned(Quat::turn(right, -angle)));
        if (neck) neck.setWorld(neck.world().mix(head, .8f));       // and keep looking ahead
    }
    // Brings the wrist to a place and turns the hand, as far as the share says.
    static void reach(Side& s, int sign, Vec wanted, const Axes& flat, Vec pole, float share) {
        const Vec   shoulder = s.upper.at(), wrist0 = s.hand.at();
        const Axes  hand = s.hand.world().mix(flat, share);
        const float l1 = (s.fore[0].at() - shoulder).len(), l2 = (wrist0 - s.fore[0].at()).len();
        const Arm   arm = bend(shoulder, wrist0 + (wanted - wrist0)*share, l1, l2, pole);
        const auto  aim = [](Bone& b, Vec child, Vec to) { b.setWorld(b.world().turned(between(child - b.at(), to - b.at()))); };
        aim(s.upper, s.fore[0].at(), arm.elbow);
        aim(s.fore[0], s.hand.at(), arm.wrist);
        // The forearm turns with the hand over its whole length, or the wrist would look wrung out.
        const Axes f = s.fore[0].world();
        Vec across = hand.z*float(-sign);
        across = across - f.x*across.dot(f.x);
        if (across.len() > .1f) {
            const float turn = std::atan2(across.dot(f.z), across.dot(f.y));
            for (int k = 1; k < 3; ++k) {
                const Axes a = s.fore[k].world();
                s.fore[k].setWorld(a.turned(Quat::turn(a.x, turn*.4f)));
            }
        }
        s.hand.setWorld(hand);
    }
    void place(Side& s, int sign, const Hands::Grip& g, Vec dir) {
        constexpr float palmAlong = 5.5f, palmDeep = 2.6f;          // from the wrist to the middle of the palm
        // Fingers up along the ball, the palm on it. The thumbs point at each other.
        reach(s, sign, g.palm - g.fingers*palmAlong + g.out*palmDeep, {g.fingers, g.out, g.fingers.cross(g.out)},
            dir.cross(Z)*(.75f*sign) - Z*.7f - dir*.25f, weight);
        constexpr float spread[]{0, .10f, .03f, -.05f, -.13f};
        for (int d = 0; d < 5; ++d)
            for (int k = 0; k < 3; ++k) {
                auto& b = s.finger[d][k];
                if (!b) continue;
                Axes open = k ? finger(d ? .22f : .15f) : finger(.12f, spread[d]*float(-sign));
                if (!d && !k) {                                     // the thumb as it is in the game's own rest pose
                    const float m = float(-sign);
                    open = Axes{{.58f, -.30f, .75f*m}, {-.70f, .29f, .66f*m}, {}}.tidy();
                }
                b.setLocal(b.local().mix(open, weight));
            }
        s.hand.update();
        const Axes h = s.hand.world();
        s.gap = (s.hand.at() + h.x*palmAlong - h.y*palmDeep - g.palm).len();
    }
    // wanted is false while the arms are needed for something else, such as a punch.
    // theirs is true with a camera after which the game poses the body once more. It would undo the arms and leave the fingers
    // on the ball, so then the whole body is left to the game at once.
    void update(RE::NiNode* root, Vec centre, Vec moved, float radius, Vec feet, bool wanted, bool theirs, float dt) {
        find(root);
        bool stale = false;
        each([&](Bone& b) { stale |= b.begin(); });
        if (stale) {
            RE::NiUpdateData data{};
            root->Update(data);
        }
        const Vec way{centre.x - feet.x, centre.y - feet.y, 0};
        const float off = way.len();
        // Pressed against a wall the ball is inside the player, and there is nothing to lay the hands on.
        if (off < radius + 3 || !side[0].complete() || !side[1].complete()) wanted = false;
        if (theirs) weight = 0, wanted = false;
        weight += ((wanted ? 1.f : 0.f) - weight)*ease(dt, wanted ? 9.f : 24.f);
        const Vec dir = off > 1 ? way*(1/off) : Vec{0, 1, 0};
        hands.roll(moved.dot(dir), dt);
        if (weight < .01f) {
            weight = 0;
            return;
        }
        const float near = std::clamp((radius + 22 - off)/16, 0.f, 1.f);
        lean(dir.cross(Z), weight*(.07f + .13f*hands.moving));
        for (int i = 0; i < 2; ++i) place(side[i], i ? 1 : -1, hands.hand(i ? 1 : -1, centre, radius, dir, near), dir);
    }
};
}
