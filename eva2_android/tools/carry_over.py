#!/usr/bin/env python3
"""Copies the browser version's host code into the build folder and puts the phone's parts in.

The browser version stays the one place where the game's port is worked on, and nothing is written to it. Each change
below names the text it replaces; if that is not there exactly once the build stops and says so, instead of quietly
leaving the change out.
"""
import sys
from pathlib import Path

CHANGES = {
    # The game's own messages and list of saves are shown by the app (Dialogs.kt).
    'devices.cpp': [
        ('''#ifdef __EMSCRIPTEN__
    shown = EM_ASM_INT({
        if (!Module.pspMessage) return 0;
        Module.pspMessage({ text: UTF8ToString($0), question: !!$1, no: !!$2 });
        return 1;
    }, text.c_str(), options & 0x10u, options & 0x100u) != 0;
#endif''', '''    shown = eva2::ask_message(text, (options & 0x10u) != 0u, (options & 0x100u) != 0u);'''),
        ('#include "kernel.hpp"\n', '#include "kernel.hpp"\n#include "app.hpp"\n'),
    ],
    'savedata.cpp': [
        ('''#ifdef __EMSCRIPTEN__
            std::string json''', '''            std::string json'''),
        ('''            if (EM_ASM_INT({ return Module.pspSaveDialog ? (Module.pspSaveDialog(JSON.parse(UTF8ToString($0))), 1) : 0; }, json.c_str()))
                return 0u;
            savedata_choose(focus);
#else
            const char *forced = std::getenv("PSPWEB_SAVE_CHOICE");
            savedata_choose(forced != nullptr ? std::atoi(forced) : focus);
#endif''', '''            if (!eva2::ask_saves(json)) savedata_choose(focus);'''),
        ('#include "kernel.hpp"\n', '#include "kernel.hpp"\n#include "app.hpp"\n#include "save_files.hpp"\n'),
        # A phone can be full or go off while it saves: save_files.hpp says how it is written there. The game waits for that as
        # it does on the console, whose memory stick is slow too, and the player hears when it could not be done.
        ('''// Puts the files of a save in place, all of them or none: the folder is made anew beside the old one, which goes only then.
bool put_files(const fs::path &folder, const Files &files) {
    const fs::path fresh = folder.parent_path() / ".new", old = folder.parent_path() / ".old";
    std::error_code ec, ignored;
    fs::remove_all(fresh, ignored);
    fs::create_directories(fresh, ec);
    const bool replaces = !ec && fs::exists(folder, ec);
    if (replaces) fs::copy(folder, fresh, fs::copy_options::recursive, ec);
    bool done = !ec;
    for (const auto &[name, data] : files) {
        std::ofstream out(fresh / name, std::ios::binary | std::ios::trunc);
        out.write(data.data(), static_cast<std::streamsize>(data.size()));
        out.close();
        done = done && out;
    }
    if (done && replaces) {
        fs::remove_all(old, ignored);
        fs::rename(folder, old, ec);
    }
    if (done && !ec) {
        fs::rename(fresh, folder, ec);
        if (ec && replaces) fs::rename(old, folder, ignored);
    }
    done = done && !ec;
    fs::remove_all(done ? old : fresh, ignored);
    return done;
}

''', ''),
        ('return put_files(d, files) ? 0u : kSaveAccessError;', 'saving_ = eva2::start_save(d, std::move(files));\n        return 0u;'),
        ('    fs::path root() const {', '''    bool saving(std::uint32_t p) {
        if (!saving_.valid()) return false;
        if (saving_.wait_for(std::chrono::seconds(0)) == std::future_status::timeout) return true;
        if (const std::error_code error = saving_.get()) {
            m_.store32(p + kResult, kSaveAccessError);
            eva2::save_failed(eva2::no_room(error));
        }
        return false;
    }

    fs::path root() const {'''),
        ('    const fs::path &memstick_;\n', '    const fs::path &memstick_;\n    std::future<std::error_code> saving_;\n'),
        ('sd.status == 2u && !sd.waiting)', 'sd.status == 2u && !sd.waiting && !sd.store->saving(sd.params))'),
        # Both read the saves, or write them.
        ('        Store &s = *sd.store;\n        auto &m', '        Store &s = *sd.store;\n        const auto held = eva2::hold_saves(s.root());\n        auto &m'),
        ('    Store &s = *sd.store;\n    const std::uint32_t p', '    Store &s = *sd.store;\n    const auto held = eva2::hold_saves(s.root());\n    const std::uint32_t p'),
    ],
    # The console's own letters come with the game's other files (platform_files.hpp).
    'font.cpp': [
        ('#include "kernel.hpp"\n', '#include "kernel.hpp"\n#include "platform_files.hpp"\n'),
        ('            std::ifstream file(flash_root_ / "font" / entry.file, std::ios::binary);\n            if (!file) continue;\n',
         '            const auto file = eva2::map_file(std::string("flash0/font/") + entry.file);\n            if (file.empty()) continue;\n'),
        ('            font.data.assign(std::istreambuf_iterator<char>(file), {});\n', '            font.data.assign(file.begin(), file.end());\n'),
    ],
    # Only for the disc does the engine say which file is opened; the test on the Mac has it as a folder.
    'io.cpp': [
        ('    files_[fd] = OpenFile{file, nullptr, 0u, psp_path};\n    finish(ctx, static_cast<std::uint32_t>(fd));\n',
         '    files_[fd] = OpenFile{file, nullptr, 0u, psp_path};\n    if (open_watch_ != nullptr) open_watch_(psp_path);\n'
         '    finish(ctx, static_cast<std::uint32_t>(fd));\n'),
        ('        open.file = open_host_file(host_path(psp_path), fopen_mode(ctx.gpr[5]));\n    }\n    const bool ok',
         '        open.file = open_host_file(host_path(psp_path), fopen_mode(ctx.gpr[5]));\n'
         '        if (open.file != nullptr && open_watch_ != nullptr) open_watch_(psp_path);\n    }\n    const bool ok'),
    ],
    # The two threads wake each other instead of looking again and again.
    'ge_worker.hpp': [
        ('    void call(std::function<void()> work);\n',
         '    void call(std::function<void()> work);\n'
         '    // Waits until `done` says so; the GE thread looks after each piece of work, and in one when it calls progress().\n'
         '    void wait_until(const std::function<bool()> &done) const;\n'
         '    void progress() const;\n'),
        ('    std::thread thread_;\n',
         '    eva2::Thread thread_;\n'
         '    mutable std::mutex progress_mutex_;\n'
         '    mutable std::condition_variable progress_;\n'
         '    mutable std::atomic<int> waiters_{0};\n'),
        ('#include <thread>\n', '#include <thread>\n#include "thread.hpp"\n'),
    ],
    'ge_worker.cpp': [
        ('    thread_ = std::thread([this] {', '    thread_ = eva2::Thread("eva2 graphics", [this] {'),
        ('    while (!finished.load()) relax();\n}\n', '''    wait_until([&] { return finished.load(); });
}

void GeWorker::progress() const {
    if (waiters_.load() == 0) return;
    { std::lock_guard<std::mutex> lock(progress_mutex_); }
    progress_.notify_all();
}

void GeWorker::wait_until(const std::function<bool()> &done) const {
    if (done()) return;
    waiters_.fetch_add(1);
    {
        std::unique_lock<std::mutex> lock(progress_mutex_);
        progress_.wait(lock, done);
    }
    waiters_.fetch_sub(1);
}
'''),
        ('''    while (completed_.load() == seen && now_ms() - start < max_ms) {
#ifdef __EMSCRIPTEN__
        relax();
#else
        std::this_thread::sleep_for(std::chrono::microseconds(50));
#endif
    }''', '''    // What is all but finished is not worth a sleep.
    while (completed_.load() == seen && now_ms() - start < 0.02) eva2::pause_briefly();
    if (completed_.load() != seen) return;
    waiters_.fetch_add(1);
    {
        std::unique_lock<std::mutex> lock(progress_mutex_);
        progress_.wait_for(lock, std::chrono::duration<double, std::milli>(max_ms), [&] { return completed_.load() != seen; });
    }
    waiters_.fetch_sub(1);'''),
        ('    run_inline(work);\n    if (is_long)', '    run_inline(work);\n    progress();\n    if (is_long)'),
    ],
    # Unpacking a picture never comes before the game's own two threads, from which the loader has its priority.
    'hd_textures.cpp': [
        ('            static_cast<HdTextures *>(self)->run();\n', '            eva2::step_back("eva2 pictures");\n            static_cast<HdTextures *>(self)->run();\n'),
        ('#include <pthread.h>\n', '#include <pthread.h>\n#include "thread.hpp"\n'),
    ],
    # The picture goes straight into the window: in its place there, and smoothed as browsers do.
    'ge_gl.cpp': [
        ('#include "ge_gl.hpp"\n', '#include "ge_gl.hpp"\n#include "app.hpp"\n'),
        ('    glBindFramebuffer(GL_FRAMEBUFFER, out_fbo);\n    glViewport(0, 0, out_width, out_height);\n    glDisable(GL_SCISSOR_TEST);\n',
         '    glBindFramebuffer(GL_FRAMEBUFFER, out_fbo);\n'
         '    if (out_fbo == 0u) glViewport(eva2::g_picture_place.x, eva2::g_picture_place.y, out_width, out_height);\n'
         '    else glViewport(0, 0, out_width, out_height);\n    glDisable(GL_SCISSOR_TEST);\n'),
        ('''    glUniform1i(u_present_tex_, 0);
''', '''    glUniform1i(u_present_tex_, 0);
    if (out_fbo == 0u) {
        static const GLuint smooth = [] {
            GLuint sampler = 0;
            glGenSamplers(1, &sampler);
            glSamplerParameteri(sampler, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
            glSamplerParameteri(sampler, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
            glSamplerParameteri(sampler, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
            glSamplerParameteri(sampler, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
            return sampler;
        }();
        glBindSampler(0, smooth);
    }
'''),
        ('''    glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
    glBindVertexArray(0);
''', '''    glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
    glBindSampler(0, 0);
    glBindVertexArray(0);
'''),
        # Smoothing must not reach past the picture's edge into what else is in its buffer.
        ('''precision mediump float;
uniform sampler2D u_tex;
in vec2 v_uv;
out vec4 o_color;
void main() { o_color = vec4(texture(u_tex, v_uv).rgb, 1.0); }
''', '''precision highp float;
uniform sampler2D u_tex;
uniform vec2 u_rect;
uniform vec2 u_origin;
in vec2 v_uv;
out vec4 o_color;
void main() {
    vec2 half_texel = 0.5 / vec2(textureSize(u_tex, 0));
    o_color = vec4(texture(u_tex, clamp(v_uv, u_origin + half_texel, u_origin + u_rect - half_texel)).rgb, 1.0);
}
'''),
    ],
}

SKIP = {'main.cpp', 'webfs.cpp', 'warm_units.cpp', 'warm_units.hpp'}


def main():
    source, target = Path(sys.argv[1]), Path(sys.argv[2])
    target.mkdir(parents=True, exist_ok=True)
    wrong = []
    names = set()
    for path in sorted(source.iterdir()):
        if path.suffix not in ('.cpp', '.hpp') or path.name in SKIP:
            continue
        names.add(path.name)
        text = path.read_text()
        for old, new in CHANGES.get(path.name, []):
            found = text.count(old)
            if found != 1:
                wrong.append(f'{path.name}: found {found} times instead of once:\n{old}')
                continue
            text = text.replace(old, new)
        out = target / path.name
        if not out.exists() or out.read_text() != text:
            out.write_text(text)
    for name in CHANGES.keys() - names:
        wrong.append(f'{name} is not there any more')
    for old in target.iterdir():
        if old.name not in names:
            old.unlink()
    if wrong:
        sys.exit('The browser version has changed where the phone version differs from it:\n\n' + '\n\n'.join(wrong))


if __name__ == '__main__':
    main()
