// SPDX-License-Identifier: GPL-3.0-only
// Where the ball is and how it has rolled. No engine types, so follow_test.cpp can run it without the game.
// Game units, Z up. Yaw 0 looks along +Y and grows clockwise, as in the game.
#pragma once
#include <algorithm>
#include <cmath>
#include <optional>

namespace src {
constexpr float pi = 3.14159265358979f;

struct Vec {
    float x{}, y{}, z{};
    constexpr Vec operator+(Vec a) const { return {x+a.x, y+a.y, z+a.z}; }
    constexpr Vec operator-(Vec a) const { return {x-a.x, y-a.y, z-a.z}; }
    constexpr Vec operator*(float v) const { return {x*v, y*v, z*v}; }
    constexpr float dot(Vec a) const { return x*a.x + y*a.y + z*a.z; }
    constexpr Vec cross(Vec a) const { return {y*a.z-z*a.y, z*a.x-x*a.z, x*a.y-y*a.x}; }
    float len() const { return std::sqrt(dot(*this)); }
    bool sane() const { return std::isfinite(x) && std::isfinite(y) && std::isfinite(z); }
};
inline constexpr Vec Z{0, 0, 1};
inline Vec ahead(float yaw) { return {std::sin(yaw), std::cos(yaw), 0}; }
inline Vec right(float yaw) { return {std::cos(yaw), -std::sin(yaw), 0}; }
inline float wrap(float a) { return std::remainder(a, 2*pi); }
// Share of the remaining way covered in dt, the same at any frame rate.
inline float ease(float dt, float rate) { return -std::expm1(-std::max(0.f, dt)*rate); }

struct Quat {
    float w{1};
    Vec v{};
    static Quat turn(Vec axis, float angle) {
        const float n = axis.len();
        return n > 1e-6f ? Quat{std::cos(angle/2), axis*(std::sin(angle/2)/n)} : Quat{};
    }
    Quat operator*(Quat b) const { return {w*b.w - v.dot(b.v), b.v*w + v*b.w + v.cross(b.v)}; }
    Quat unit() const { const float k = 1/std::sqrt(w*w + v.dot(v)); return {w*k, v*k}; }
    Vec apply(Vec p) const { const Vec t = v.cross(p)*2; return p + t*w + v.cross(t); }
};

struct Place {
    float ahead{}, side{};      // from the feet, side is positive to the right
};

// What the follower asks of the world. Both return nothing when the ray is free.
struct World {
    virtual std::optional<float> floor(Vec from, float fall) const = 0;            // height of the surface below
    virtual std::optional<float> wall(Vec from, Vec direction, float reach) const = 0;      // distance to it
    virtual ~World() = default;
};

struct Follower {
    static constexpr float step = 40, jump = 160, snapDistance = 300;
    static constexpr float drop = 900;       // units a second
    static constexpr float swing = 9;        // radians a second, so an about-face carries the ball around in a third of a second
    float radius{64};
    bool  live{};
    Vec   centre{}, before{}, target{};      // one centre for the picture and for contact
    Quat  spin{};
    float rolled{};                          // horizontal way in units
    float heading{}, open{1}, ground{};
    float slope{}, hit{-1};                  // of the last look for a wall, hit is -1 when the way is free
    Place place{};
    Vec   feet{};

    void reset() { *this = Follower{radius}; }
    explicit Follower(float r = 64) : radius(r) {}

    // Walk outward from the feet. A rise or drop taller than a step is furniture, a car or a ledge, not ground.
    float walkGround(const World& w, Vec from, Vec to) const {
        float g = from.z;
        if (auto f = w.floor(from + Z*step, step + jump)) g = *f;
        const Vec d{to.x-from.x, to.y-from.y, 0};
        const int n = std::max(1, int(std::ceil(d.len()/26)));
        for (int i = 1; i <= n; ++i) {
            const Vec p = from + d*(float(i)/n);
            if (auto f = w.floor({p.x, p.y, g+step}, 2*step)) g = *f;
        }
        return g;
    }
    // Lowest centre at which the sphere rests on the ground around g, so it climbs stairs and slopes without sinking in.
    float rest(const World& w, Vec p, float g) const {
        float z = g + radius;
        for (const float ring : {.45f, .8f})
            for (int i = 0; i < 4; ++i) {
                const float a = (i + (ring > .5f ? .5f : 0.f))*pi/2, d = ring*radius;
                if (auto f = w.floor({p.x + d*std::cos(a), p.y + d*std::sin(a), g+step}, 2*step))
                    z = std::max(z, *f + std::sqrt(radius*radius - d*d));
            }
        return z;
    }

    void update(const World& w, Vec newFeet, float yaw, Place wanted, float dt) {
        if (!newFeet.sane() || !std::isfinite(yaw)) return;
        dt = std::clamp(dt, 0.f, .25f);
        const bool snap = !live || (newFeet - feet).len() > snapDistance;
        feet = newFeet;
        if (snap) heading = yaw, place = wanted, open = 1;
        // The feet are followed without delay. Only the way around the player is eased, along an arc.
        heading = wrap(heading + std::clamp(wrap(yaw - heading)*ease(dt, 20), -swing*dt, swing*dt));
        place.ahead += (wanted.ahead - place.ahead)*ease(dt, 9);
        place.side += (wanted.side - place.side)*ease(dt, 9);
        const Vec   arm = ahead(heading)*place.ahead + right(heading)*place.side;
        const float reach = std::max(1.f, arm.len());
        const Vec   dir = arm*(1/reach);

        // Look along the ground, not level, or the upper steps of a staircase would count as a wall.
        // Closer than four fifths of the way the ball would swallow the player. It sinks into the wall instead.
        float fit = 1;
        // The feet hang in the air on the way down, so the slope starts from the ground under them.
        const float base = w.floor(feet + Z*step, step + jump).value_or(feet.z);
        const float rise = (walkGround(w, feet, feet + arm) - base)/reach, slant = std::sqrt(1 + rise*rise);
        slope = rise, hit = -1;
        if (auto h = w.wall(feet + Z*radius, (dir + Z*rise)*(1/slant), (reach + radius)*slant)) {
            hit = *h/slant;
            fit = std::clamp((hit - radius)/reach, .8f, 1.f);
        }
        open = snap ? fit : open + (fit - open)*ease(dt, fit < open ? 22.f : 8.f);

        target = feet + arm*open;
        ground = walkGround(w, feet, target);
        target.z = rest(w, target, ground) + .5f;
        Vec next = target;
        // Up within a few frames, down no faster than a fall, so a ledge is rolled off and not skipped.
        if (!snap) next.z = std::max({centre.z + (target.z - centre.z)*ease(dt, 25), centre.z - drop*dt, target.z - 32});

        before = snap ? next : centre;
        const Vec moved{next.x-before.x, next.y-before.y, 0};
        centre = next;
        live = true;
        if (const float way = moved.len(); way > 1e-3f) {
            spin = (Quat::turn(Z.cross(moved), way/radius)*spin).unit();
            rolled += way;
        }
    }
    // Against the path since the last frame, so a fast ball cannot pass over a small thing.
    // The ball rides up on whatever lies under it, so it reaches a little further than its surface.
    static constexpr float grip = 10;
    float gap(Vec p, float size) const {
        const Vec   ab = centre - before;
        const float t = std::clamp((p - before).dot(ab)/std::max(1e-6f, ab.dot(ab)), 0.f, 1.f);
        return (p - before - ab*t).len() - radius - size;
    }
    bool touches(Vec p, float size) const { return gap(p, size) <= grip; }
};
}
