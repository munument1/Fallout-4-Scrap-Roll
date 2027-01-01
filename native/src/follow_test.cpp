// SPDX-License-Identifier: GPL-3.0-only
// Motion checks without the game.
#include "follow.hpp"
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
        check("rests against a wall", std::abs(f.centre.y - 56) < 1, f.centre.y);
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
    std::printf(failed ? "%d failed\n" : "All motion checks passed.\n", failed);
    return failed != 0;
}
