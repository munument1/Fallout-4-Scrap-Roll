// SPDX-License-Identifier: GPL-3.0-only
// Motion checks without the game.
#include "follow.hpp"
#include "layer.hpp"
#include "reach.hpp"
#include <cstdio>
#include <functional>
using namespace src;

static int failed = 0;
static void check(const char* name, bool ok, float value) {
    std::printf("%s  %-44s %.3f\n", ok ? "ok  " : "FAIL", name, value);
    failed += !ok;
}
struct Land : World {
    std::function<float(float, float)> height = [](float, float) { return 0.f; };
    float wallY = 1e9f;
    std::optional<float> floor(Vec a, float fall) const override {
        const float h = height(a.x, a.y);
        return h <= a.z && h >= a.z - fall ? std::optional(h) : std::nullopt;
    }
    std::optional<float> wall(Vec a, Vec d, float reach) const override {
        for (float s = 0; s < reach; s += 1)
            if (height(a.x + d.x*s, a.y + d.y*s) > a.z + d.z*s) return s;
        if (d.y <= 1e-4f) return {};
        const float t = (wallY - a.y)/d.y;
        return t >= 0 && t <= reach ? std::optional(t) : std::nullopt;
    }
};
int main() {
    const Place front{96, 0};
    for (const float fps : {20.f, 60.f, 144.f}) {
        Land land; Follower f; Vec p{};
        f.update(land, p, 0, front, 0);
        float worst = 0;
        for (int i = 0; i < int(fps*2); ++i) {
            p.y += 343/fps;
            f.update(land, p, 0, front, 1/fps);
            worst = std::max(worst, std::abs(f.centre.y - p.y - 96));
        }
        check("walking, distance error", worst < .05f, worst);
        check("walking, turn matches the way", std::abs(f.rolled - 686) < 1, f.rolled);
        // After half a turn forward the top of the ball is at the bottom, and a quarter turn brings it to the front.
        Follower q; q.update(land, {}, 0, front, 0);
        for (int i = 1; i <= 20; ++i) q.update(land, {0, i*q.radius*pi/40, 0}, 0, front, 1/fps);
        check("top of the ball moves forward", q.spin.apply(Z).y > .99f, q.spin.apply(Z).y);
        const Vec rest = f.centre; const float way = f.rolled;
        for (int i = 0; i < 60; ++i) f.update(land, p, 0, front, 1/fps);
        check("standing, no drift", (f.centre - rest).len() < .01f && f.rolled - way < .01f, (f.centre - rest).len());
        float nearest = 1e9f, fastest = 0;
        for (int i = 0; i < int(fps); ++i) {
            const Vec old = f.centre;
            f.update(land, p, pi*.97f, front, 1/fps);
            nearest = std::min(nearest, (Vec{f.centre.x, f.centre.y, 0} - p).len());
            fastest = std::max(fastest, (f.centre - old).len());
        }
        check("about-face keeps its distance", nearest > 95.9f, nearest);
        check("about-face does not jump", fastest < 9.1f*96/fps, fastest);
        check("about-face arrives", std::abs(wrap(f.heading - pi*.97f)) < .01f, f.heading);
    }
    {
        Land land; Follower f; float worst = 0, sunk = 0, near = 1e9f;
        land.height = [](float, float y) { return y < 200 ? 0.f : std::min(12.f, std::ceil((y-200)/20))*13; };      // 12 steps, 33 degrees
        for (int i = 0; i <= 120; ++i) {
            const float y = i*4.f, before = f.centre.z;
            f.update(land, {0, y, land.height(0, y)}, 0, front, 1/60.f);
            if (i) worst = std::max(worst, std::abs(f.centre.z - before));
            near = std::min(near, f.centre.y - y);
            sunk = std::max(sunk, land.height(0, f.centre.y) + 64 - f.centre.z);
        }
        check("stairs, largest rise in a frame", worst < 9, worst);
        check("stairs, depth below rest", sunk < 10, sunk);
        check("stairs, ball stays ahead", near > 90, near);
        check("stairs, on the upper floor", std::abs(f.centre.z - 220.5f) < 1, f.centre.z);
    }
    {
        Land land; Follower f; float near = 1e9f;
        land.height = [](float, float y) { return y < 100 ? 156.f : std::max(0.f, 156 - std::ceil((y-100)/20)*13); };
        for (int i = 0; i <= 120; ++i) {
            const float y = i*4.f, air = y > 110 && y < 300 ? 55.f : 0.f;       // feet above the steps, as the game has them
            f.update(land, {0, y, land.height(0, y) + air}, 0, front, 1/60.f);
            near = std::min(near, f.centre.y - y);
        }
        check("stairs down, ball stays ahead", near > 90, near);
    }
    {
        Land land; Follower f;
        land.height = [](float, float y) { return y > 90 && y < 160 ? 70.f : 0.f; };
        f.update(land, {}, 0, front, 0);
        check("does not hop onto a table", f.centre.z < 65, f.centre.z);
    }
    {
        Land land; Follower f; float worst = 0;
        land.height = [](float, float y) { return y > 200 && y < 400 ? 38.f : 0.f; };
        f.update(land, {}, 0, front, 0);
        for (int i = 1; i <= 120; ++i) {
            const float before = f.centre.z;
            f.update(land, {0, i*4.f, land.height(0, i*4.f)}, 0, front, 1/60.f);
            worst = std::max(worst, std::abs(f.centre.z - before));
        }
        Follower q; float fall = 0;
        land.height = [](float, float y) { return y < 200 ? 150.f : 0.f; };
        q.update(land, {0, 0, 150}, 0, front, 0);
        for (int i = 1; i <= 120; ++i) {
            const float before = q.centre.z;
            q.update(land, {0, i*4.f, land.height(0, i*4.f)}, 0, front, 1/60.f);
            fall = std::max(fall, before - q.centre.z);
        }
        check("ledge of 150, largest drop in a frame", fall < 15.1f, fall);
        check("ledge of 150, lands", std::abs(q.centre.z - 64.5f) < 1, q.centre.z);
        check("kerb of 38, largest rise in a frame", worst < 14, worst);
    }
    {
        Land land; Follower f; land.wallY = 120;
        for (int i = 0; i < 90; ++i) f.update(land, {0, 0, 0}, 0, front, 1/60.f);
        check("drawn in by a wall, not into the player", std::abs(f.centre.y - front.ahead*.8f) < 1, f.centre.y);
        f.update(land, {5000, 0, 0}, 1, front, 1/60.f);
        check("teleport does not roll", f.rolled < 45, f.rolled);
    }
    {
        Land land; Follower f; f.update(land, {}, 0, front, 0); f.update(land, {0, 150, 0}, 0, front, .1f);
        check("contact along the way", f.touches({0, 160, 20}, 4), 0);
        check("contact with a can it rides over", f.touches({0, 160, -4}, 2.5f), f.gap({0, 160, -4}, 2.5f));
        check("no contact behind", !f.touches({0, -10, 5}, 4), 0);
        check("no contact beside", !f.touches({80, 200, 64}, 4), 0);
    }
    {
        const Vec shoulder{16, 0, 102};
        float worst = 0, length = 0, sink = 1e6f;
        for (int i = 0; i < 400; ++i) {
            Hands h; h.phase = i/400.f; h.moving = 1;
            const auto g = h.hand(1, {0, 88, 64.5f}, 64, {0, 1, 0});
            const Vec  wrist = g.palm - g.fingers*5.5f + g.out*2.6f;
            const Arm  a = bend(shoulder + Vec{0, 6, -1}, wrist, 18, 18.5f, Vec{.75f, -.25f, -.7f});
            if (g.holds) worst = std::max(worst, (a.wrist - wrist).len());
            length = std::max({length, std::abs((a.elbow - shoulder - Vec{0, 6, -1}).len() - 18), std::abs((a.wrist - a.elbow).len() - 18.5f)});
            sink = std::min(sink, (g.palm - Vec{0, 88, 64.5f}).len() - 64);
        }
        check("a pushing hand reaches the ball", worst < 1, worst);
        for (const float r : {44.f, 84.f, 104.f}) {
            float far = 0, high = 0; Hands b;
            const Vec c{0, 88 + (r - 64)*(r < 64 ? 1.5f : 1.f), r + .5f};
            for (int i = 0; i < 400; ++i) {
                b.roll(3, 1/60.f);
                const auto g = b.hand(1, c, r, {0, 1, 0});
                const Vec  wrist = g.palm - g.fingers*5.5f + g.out*2.6f;
                if (g.holds) far = std::max(far, (bend(shoulder + Vec{0, 6, -1}, wrist, 18, 18.5f, Vec{.75f, -.25f, -.7f}).wrist - wrist).len());
                high = std::max(high, g.palm.z);
            }
            std::printf("    radius %.0f: %.1f short of the ball, palm up to %.0f\n", r, far, high);
            check("hands stay on a ball of another size", far < 4 && high < 125, far);
        }
        check("arm bones keep their length", length < .01f, length);
        check("palms never inside the ball", sink > -.01f, sink);
        Hands h; float jump = 0; Vec last = h.hand(-1, {0, 88, 64}, 64, {0, 1, 0}).palm;
        for (int i = 0; i < 300; ++i) {
            h.roll(i < 100 ? 1.5f : i < 200 ? 6.2f : 0.f, 1/60.f);
            const Vec now = h.hand(-1, {0, 88, 64}, 64, {0, 1, 0}).palm;
            jump = std::max(jump, (now - last).len());
            last = now;
        }
        check("hands move without a jump", jump < 9, jump);
        check("hands rest when the ball does", h.moving < .02f, h.moving);
        Hands b; b.roll(0, 1/60.f); const float p0 = b.phase = .5f; b.roll(-5, 1/60.f);
        check("rolling back turns the motion round", b.phase < p0, b.phase);
    }
    {
        int wrong = 0;
        for (int i = 0; i < Layer::rows*Layer::columns; ++i) wrong += Layer::at(Layer::middle(i)) != i;
        check("fields of the layer are found again", !wrong, float(wrong));
        const auto cover = [](int things, float size) {
            Layer l;
            for (int i = 0; i < things; ++i) l.add(spread(i), size);
            return l;
        };
        int bare = 0;
        for (const float f : cover(900, 8).filled) bare += f == 0;
        check("900 things leave no bare field", bare < 6, float(bare));
        const float some = cover(300, 8).mean(), more = cover(1000, 8).mean(), lots = cover(20000, 12).mean();
        std::printf("    300 things lie %.1f deep, 1000 things %.1f\n", some, more);
        check("more things make the ball thicker", some > .5f && more > some*2, more);
        check("the layer never reaches the player", lots <= Layer::most, lots);
        Layer one; float before = -1; bool rising = true;
        for (int i = 0; i < 40; ++i) {
            const float h = one.height({0, 1, 0});
            rising &= h > before;
            before = h;
            one.add({0, 1, 0}, 8);
        }
        check("what comes later lies on top", rising && one.height({0, -1, 0}) == 0, before);
    }
    std::printf(failed ? "%d failed\n" : "All motion checks passed.\n", failed);
    return failed != 0;
}
