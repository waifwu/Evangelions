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
        # A phone can be full: a save is replaced only once the new one is on the disk, and the player hears when it is not.
        ('''bool write_all(const fs::path &path, const std::uint8_t *data, std::size_t size) {
    std::ofstream out(path, std::ios::binary | std::ios::trunc);
    if (!out) return false;
    if (size != 0u) out.write(reinterpret_cast<const char *>(data), static_cast<std::streamsize>(size));
    return static_cast<bool>(out);
}

''', ''),
        ('''        fs::create_directories(d, ec);
        if (ec) return kSaveAccessError;
''', '''        eva2::SaveFiles files(d);
'''),
        ('''            if ((data == nullptr && size != 0u) || !write_all(d / file, data, size)) return kSaveAccessError;
''', '''            if (data == nullptr && size != 0u) return kSaveAccessError;
            files.write(file, data, size);
'''),
        ('            if (!write_all(d / "PARAM.SFO", bytes.data(), bytes.size())) return kSaveAccessError;\n',
         '            files.write("PARAM.SFO", bytes.data(), bytes.size());\n'),
        ('write_all(d / kSystemFiles[i], bytes, length);\n        }\n        return 0u;\n',
         'files.write(kSystemFiles[i], bytes, length);\n        }\n        return files.finish() ? 0u : kSaveAccessError;\n'),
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
        ('        open.file = std::fopen(host_path(psp_path).string().c_str(), fopen_mode(ctx.gpr[5]));\n    }\n    const bool ok',
         '        open.file = std::fopen(host_path(psp_path).string().c_str(), fopen_mode(ctx.gpr[5]));\n'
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
        ('    run_inline(work);\n    return true;\n', '    run_inline(work);\n    progress();\n    return true;\n'),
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
