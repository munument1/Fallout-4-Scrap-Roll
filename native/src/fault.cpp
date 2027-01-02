// SPDX-License-Identifier: GPL-3.0-only
// Test builds only: where the game was when it broke down, as offsets into the two modules.
#include <Windows.h>
#include <atomic>
#include <cstdint>
#include <format>
#include <string>
#include <string_view>

namespace {
void (*tell)(const std::string&);
long __stdcall crashed(EXCEPTION_POINTERS* e) {
    static std::atomic<int> times{};
    if (e->ExceptionRecord->ExceptionCode != 0xC0000005 || ++times > 4) return 0;
    const auto place = [](std::uintptr_t a, bool any = false) -> std::string {
        HMODULE m{};
        if (!GetModuleHandleExW(6, reinterpret_cast<const wchar_t*>(a), &m)) return {};
        wchar_t name[260]{};
        GetModuleFileNameW(m, name, 260);
        std::wstring_view n{name};
        n = n.substr(n.rfind(L'\\') + 1);
        if (any) return std::format("{}+{:X}", std::string(n.begin(), n.end()), a - reinterpret_cast<std::uintptr_t>(m));
        if (n != L"Fallout4.exe" && n != L"ScrapRollCollector.dll") return {};
        return std::format("{}+{:X}", n == L"Fallout4.exe" ? "game" : "own", a - reinterpret_cast<std::uintptr_t>(m));
    };
    std::string trail;
    const auto* sp = reinterpret_cast<const std::uintptr_t*>(e->ContextRecord->Rsp);
    const auto* end = reinterpret_cast<const std::uintptr_t*>(reinterpret_cast<NT_TIB*>(NtCurrentTeb())->StackBase);
    for (int i = 0, n = 0; i < 700 && sp + i < end && n < 28; ++i)
        if (const auto s = place(sp[i]); !s.empty()) trail += s + " ", ++n;
    std::string others;
    for (int i = 0, n = 0; i < 700 && sp + i < end && n < 12; ++i)
        if (const auto s = place(sp[i], true); !s.empty()) others += s + " ", ++n;
    tell("fault among " + others);
    tell(std::format("fault at {} touching {:X}, thread {}, stack {}", place(e->ContextRecord->Rip, true), e->ExceptionRecord->ExceptionInformation[1], GetCurrentThreadId(), trail));
    return 0;
}
}
unsigned long watchFaults(void (*to)(const std::string&)) {
    tell = to;
    AddVectoredExceptionHandler(1, crashed);
    return GetCurrentThreadId();
}
