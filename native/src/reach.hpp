// SPDX-License-Identifier: GPL-3.0-only
// Where two hands go to roll the ball. No engine types, so follow_test.cpp can run it without the game.
#pragma once
#include "follow.hpp"

namespace src {
struct Axes {                       // the axes of a node, given in the world or in its parent
    Vec x{1, 0, 0}, y{0, 1, 0}, z{0, 0, 1};
    Axes tidy() const {
        const Vec a = x*(1/std::max(1e-6f, x.len())), c = a.cross(y), d = c*(1/std::max(1e-6f, c.len()));
        return {a, d.cross(a), d};
    }
    Axes mix(const Axes& b, float t) const { return Axes{x + (b.x - x)*t, y + (b.y - y)*t, z + (b.z - z)*t}.tidy(); }
    Axes turned(Quat q) const { return {q.apply(x), q.apply(y), q.apply(z)}; }
};
inline Vec unit(Vec v) { return v*(1/std::max(1e-6f, v.len())); }
// Shortest turn that brings a onto b.
inline Quat between(Vec a, Vec b) {
    a = unit(a), b = unit(b);
    const float c = std::clamp(a.dot(b), -1.f, 1.f);
    if (c > .999999f) return {};
    if (c < -.9999f) return Quat::turn(std::abs(a.z) < .9f ? a.cross(Z) : a.cross({1, 0, 0}), pi);
    return Quat::turn(a.cross(b), std::acos(c));
}

// The elbow for a wrist that may be out of reach. The wrist moves in to where the arm can go.
struct Arm { Vec elbow, wrist; };
inline Arm bend(Vec shoulder, Vec wrist, float upper, float lower, Vec pole) {
    Vec way = wrist - shoulder;
    const float far = std::clamp(way.len(), std::abs(upper - lower) + 1, (upper + lower)*.985f);
    way = unit(way);
    const float along = (far*far + upper*upper - lower*lower)/(2*far);
    const Vec   side = unit(pole - way*pole.dot(way));
    return {shoulder + way*along + side*std::sqrt(std::max(0.f, upper*upper - along*along)), shoulder + way*far};
}

// The side of the ball that faces the player comes up when it rolls away. Each hand goes up with it, lets go and comes back down.
struct Hands {
    static constexpr float low = .20f, high = .78f, still = .50f;     // height on the ball, radians above its middle
    static constexpr float aside = .27f;                             // to the left or right, radians
    static constexpr float push = .6f;                               // share of a turn in which a hand pushes
    float phase{}, moving{}, speed{};
    struct Grip {
        Vec  palm{}, out{};         // where the palm is and the way the ball's surface faces there
        Vec  fingers{};             // up along the surface
        bool holds{};
    };
    void roll(float way, float dt) {       // units rolled away from the player since the last frame
        const float now = dt > 1e-4f ? std::abs(way)/dt : 0;
        speed += (now - speed)*ease(dt, 20);
        moving += ((speed > 12 ? 1.f : 0.f) - moving)*ease(dt, 7);
        // At walking speed the hands stay with the surface. Faster than that they would only flicker.
        const float turn = std::max(64*(high - low)/push, speed*.42f);
        phase += way/turn;
        phase -= std::floor(phase);
    }
    // side is -1 for the left hand, dir points from player to ball. Near is 1 when a wall has pushed the ball up against the player:
    // then the hands go higher, where the round of the ball leaves them room.
    Grip hand(int side, Vec centre, float radius, Vec dir, float near = 0) const {
        float t = phase + (side < 0 ? 0 : .5f);
        t -= std::floor(t);
        const bool  holds = t < push;
        const float back = holds ? 0 : (t - push)/(1 - push), swing = back*back*(3 - 2*back);
        const float up = holds ? low + (high - low)*t/push : high + (low - high)*swing;
        // On a ball of another size the same angles would be out of reach. The hands stay about as high and travel as far.
        const float scale = radius/64, tip = scale > 1 ? (1 - scale)*.5f : (1 - scale)*.45f, wide = aside/scale;
        const float e = tip + near*(scale > 1 ? .15f : .4f) + still/std::max(1.f, scale) + (up - still)*moving*(scale > 1 ? 1/scale : 1 - 2*(1 - scale)), lift = holds ? 0 : 7*std::sin(pi*back)*moving;
        const Vec   right = dir.cross(Z), flat = dir*-std::cos(wide) + right*(side*std::sin(wide));
        Grip g;
        g.out = flat*std::cos(e) + Z*std::sin(e);
        g.fingers = flat*-std::sin(e) + Z*std::cos(e);
        g.palm = centre + g.out*(radius + lift);
        g.holds = holds || moving < .5f;
        return g;
    }
};
}
