// SPDX-License-Identifier: GPL-3.0-only
#pragma once
#include "follow.hpp"
#include <array>

namespace src {
// How thick the things lie on the ball, in 288 fields of the same size. What comes later lies on top. Lengths belong to a ball of 64.
// Directions spread evenly over the ball, in an order that is even from the start. Height and angle need ratios of their own:
// with the golden one in both, everything lay on a single line around the ball.
inline Vec spread(int i) {
    const float h = 1 - 2*std::fmod((i%100000 + .5f)*.7548777f, 1.f), a = std::fmod((i%100000 + .5f)*.5698403f, 1.f)*2*pi, w = std::sqrt(std::max(0.f, 1 - h*h));
    return {w*std::cos(a), w*std::sin(a), h};
}
struct Layer {
    static constexpr int   rows = 12, columns = 24;
    static constexpr float radius = 64, field = 4*pi*radius*radius/(rows*columns), most = 20;      // the player walks 24 behind the ball
    std::array<float, rows*columns> filled{};

    static int at(Vec d) {
        const int r = std::clamp(static_cast<int>((d.z + 1)*.5f*rows), 0, rows - 1);
        const int c = std::clamp(static_cast<int>((std::atan2(d.y, d.x)/(2*pi) + .5f)*columns), 0, columns - 1);
        return r*columns + c;
    }
    static Vec middle(int i) {
        const float z = (i/columns + .5f)*2/rows - 1, a = ((i%columns + .5f)/columns - .5f)*2*pi, w = std::sqrt(1 - z*z);
        return {w*std::cos(a), w*std::sin(a), z};
    }
    float height(Vec d) const { return most*(1 - std::exp(-filled[at(d)]/most)); }
    // Things are not round and leave gaps, so they fill about a fifth of the ball around them.
    void add(Vec d, float size) {
        size = std::min(size, 40.f);
        const float near = std::cos(std::min(size/radius, 1.f));
        std::array<int, rows*columns> under{};
        int n = 0;
        for (int i = 0; i < rows*columns; ++i) if (middle(i).dot(d) > near) under[n++] = i;
        if (!n) under[n++] = at(d);
        for (int i = 0; i < n; ++i) filled[under[i]] += .8f*size*size*size/(field*n);
    }
    float mean() const {
        float all = 0;
        for (const float f : filled) all += most*(1 - std::exp(-f/most));
        return all/filled.size();
    }
};
}
