// SPDX-License-Identifier: GPL-3.0-only
// Frame updates for the collisionless Scrap Roll pivot. No keyboard interception.
#include <F4SE/F4SE.h>
#include <RE/Fallout.h>
#include <RE/B/BSScriptUtil.h>
#include <array>
#include <atomic>
#include <chrono>
#include <vector>
#include <cstdio>
#include <cmath>

F4SE_PLUGIN_VERSION = []() noexcept {
    F4SE::PluginVersionData v{};
    v.PluginVersion({0, 1, 0, 0});
    v.PluginName("ScrapRollMotion");
    v.AuthorName("Party1Noodle");
    v.UsesAddressLibrary(true);
    v.UsesAddressLibraryNG(true);
    v.IsLayoutDependent(true);
    v.IsLayoutDependentNG(true);
    v.CompatibleVersions({F4SE::RUNTIME_1_11_240});
    v.MinimumRequiredXSEVersion({0, 7, 9, 0});
    return v;
}();

namespace {
using Clock = std::chrono::steady_clock;
using Messaging = F4SE::MessagingInterface;
using List = std::vector<float>;
using Static = std::monostate;
std::atomic<unsigned> generation{1};
std::atomic<bool> loaded{false};
#ifdef SCRAPROLL_DIAGNOSTICS
void trace(const char* note) {
    FILE* file{};
    if (!fopen_s(&file, "ScrapRollMotion-test.log", "a")) {
        fprintf(file,"%s\n",note);
        fclose(file);
    }
}
#else
void trace(const char*) {}
#endif

List sample(Static, RE::TESObjectREFR* ref, float radius, float reach, bool raised, List previous,
            List arms, List mount, List sx, List sy, List sz) {
    return previous;
}
void end(Static, RE::TESObjectREFR* ref) {}

bool F4SEAPI bind(RE::BSScript::IVirtualMachine* vm) {
    trace("papyrus");
    if (!vm) return false;
    vm->BindNativeMethod("ScrapRollMotor","ReadFrame",sample,false);
    vm->BindNativeMethod("ScrapRollMotor","EndFrame",end,false);
    trace("bound");
    return true;
}
void frame() {
    if (!loaded.load()) return;
    static bool start = false;
    if (!start) {
        start=true;
        trace("task");
    }
}
void F4SEAPI message(Messaging::Message* m) {
    if (!m) return;
    switch (m->type) {
        case Messaging::kGameDataReady:
        case Messaging::kPostLoadGame: loaded = m->data != nullptr; break;
        case Messaging::kPreLoadGame: loaded = false; break;
        case Messaging::kNewGame: loaded = true; break;
        default: return;
    }
    ++generation;
    trace(loaded.load() ? "ready":"reset");
}
} // namespace

F4SE_PLUGIN_LOAD(const F4SE::LoadInterface* f4se) {
    trace("start");
    if (!f4se || f4se->IsEditor() || f4se->RuntimeVersion()!=F4SE::RUNTIME_1_11_240)
        return false;
    F4SE::InitInfo init{};
    init.hook = false;
    init.trampoline = false;
    init.log = false;
    F4SE::Init(f4se,init);
    trace("init");
    auto* scripts = F4SE::GetPapyrusInterface();
    auto* messages = F4SE::GetMessagingInterface();
    auto* tasks = F4SE::GetTaskInterface();
    if (!scripts || !messages || !tasks || tasks->Version() < 2 || !messages->RegisterListener(message))
        return false;
    // Every successful registration hands a live callback to F4SE.
    if (scripts->Register(bind)) {
        tasks->AddTaskPermanent(frame);
        trace("registered");
    }
    return true;
}
