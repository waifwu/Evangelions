#include "thread.hpp"

#include <windows.h>

#include <process.h>

#include <memory>

namespace eva2 {
namespace {

struct Start {
    std::string name;
    std::function<void()> work;
};

// Not linked: the oldest Windows 10 that the app runs on has the function in the first of these only, and would not start it.
void call_it(const std::string &name) {
    using Describe = HRESULT(WINAPI *)(HANDLE, const wchar_t *);
    static const Describe describe = [] {
        FARPROC found = nullptr;
        for (const wchar_t *library : {L"KernelBase.dll", L"kernel32.dll"})
            if (const HMODULE module = GetModuleHandleW(library); found == nullptr && module != nullptr) found = GetProcAddress(module, "SetThreadDescription");
        return reinterpret_cast<Describe>(reinterpret_cast<void *>(found));
    }();
    if (describe != nullptr) describe(GetCurrentThread(), std::wstring(name.begin(), name.end()).c_str());
}

unsigned __stdcall body(void *given) {
    const std::unique_ptr<Start> mine(static_cast<Start *>(given));
    call_it(mine->name);
    SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_ABOVE_NORMAL);
    mine->work();
    return 0;
}

} // namespace

void step_back(const char *name) {
    call_it(name);
    SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_BELOW_NORMAL);
}

Thread::Thread(const char *name, std::function<void()> work, std::size_t stack) {
    auto start = std::make_unique<Start>(Start{name, std::move(work)});
    thread_ = reinterpret_cast<void *>(_beginthreadex(nullptr, static_cast<unsigned>(stack), &body, start.get(), STACK_SIZE_PARAM_IS_A_RESERVATION, nullptr));
    if (thread_ != nullptr) start.release();
}

void Thread::join() {
    WaitForSingleObject(thread_, INFINITE);
    CloseHandle(thread_);
    thread_ = nullptr;
}

} // namespace eva2
