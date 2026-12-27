// The Kotlin side of this is Engine.kt.
#include "engine.hpp"
#include "save_files.hpp"

#include <android/bitmap.h>
#include <android/native_window_jni.h>
#include <fcntl.h>
#include <jni.h>
#include <unistd.h>

#include <algorithm>
#include <optional>

namespace {
using namespace eva2;

JavaVM *g_vm = nullptr;
jobject g_engine = nullptr; // the Kotlin object Engine

JNIEnv *here() { // stays attached: only the game's thread calls
    thread_local JNIEnv *env = nullptr;
    if (env == nullptr) g_vm->AttachCurrentThread(&env, nullptr);
    return env;
}

std::vector<std::uint8_t> pixels_of(JNIEnv *env, jobject bitmap, AndroidBitmapInfo &info) {
    void *pixels = nullptr;
    if (AndroidBitmap_getInfo(env, bitmap, &info) != 0 || AndroidBitmap_lockPixels(env, bitmap, &pixels) != 0) return {};
    std::vector<std::uint8_t> rgba(std::size_t{info.width} * info.height * 4u);
    for (std::uint32_t y = 0; y < info.height; ++y)
        std::copy_n(static_cast<const std::uint8_t *>(pixels) + std::size_t{y} * info.stride, info.width * 4u, &rgba[std::size_t{y} * info.width * 4u]);
    AndroidBitmap_unlockPixels(env, bitmap);
    return rgba;
}

class App : public engine::Host {
    // Looked up once for each: one of them comes with every touch.
    static jmethodID method(const char *name, const char *signature) {
        JNIEnv *env = here();
        const jclass type = env->GetObjectClass(g_engine);
        const jmethodID found = env->GetMethodID(type, name, signature);
        env->DeleteLocalRef(type);
        return found;
    }
    template <typename... Values>
    static void tell(jmethodID method, Values... values) {
        JNIEnv *env = here();
        env->CallVoidMethod(g_engine, method, values...);
        if (env->ExceptionCheck()) env->ExceptionDescribe(), env->ExceptionClear();
    }
    // The game's texts are UTF-8, which NewStringUTF only takes in Java's own variety.
    template <typename... Values>
    static void tell_text(jmethodID method, const std::string &text, Values... values) {
        JNIEnv *env = here();
        const jbyteArray bytes = env->NewByteArray(static_cast<jsize>(text.size()));
        env->SetByteArrayRegion(bytes, 0, static_cast<jsize>(text.size()), reinterpret_cast<const jbyte *>(text.data()));
        tell(method, bytes, values...);
        env->DeleteLocalRef(bytes);
    }

public:
    void message(const std::string &text, bool question, bool no) override {
        static const jmethodID to = method("onMessage", "([BZZ)V");
        tell_text(to, text, static_cast<jboolean>(question), static_cast<jboolean>(no));
    }
    void saves(const std::string &json) override {
        static const jmethodID to = method("onSaves", "([B)V");
        tell_text(to, json);
    }
    void unlocked(const std::string &lines) override {
        static const jmethodID to = method("onUnlocked", "([B)V");
        tell_text(to, lines);
    }
    void stopped(const std::string &reason) override {
        static const jmethodID to = method("onStopped", "([B)V");
        tell_text(to, reason);
    }
    void settings() override {
        static const jmethodID to = method("onSettings", "()V");
        tell(to);
    }
    void buzz() override {
        static const jmethodID to = method("onBuzz", "()V");
        tell(to);
    }
    void scale(int size, int limit, bool settled) override {
        static const jmethodID to = method("onScale", "(IIZ)V");
        tell(to, static_cast<jint>(size), static_cast<jint>(limit), static_cast<jboolean>(settled));
    }
    void save_failed(bool no_room) override {
        static const jmethodID to = method("onSaveFailed", "(Z)V");
        tell(to, static_cast<jboolean>(no_room));
    }
    void chosen(int row, int value) override {
        static const jmethodID to = method("onChosen", "(II)V");
        tell(to, static_cast<jint>(row), static_cast<jint>(value));
    }
} g_app;

std::string text(JNIEnv *env, jstring from) {
    const char *chars = env->GetStringUTFChars(from, nullptr);
    std::string out = chars;
    env->ReleaseStringUTFChars(from, chars);
    return out;
}

engine::Settings settings_from(JNIEnv *env, jfloatArray given) {
    float v[11]{};
    env->GetFloatArrayRegion(given, 0, 11, v);
    engine::Settings s;
    s.scale = static_cast<int>(v[0]);
    s.between = v[1] != 0;
    s.muted = v[2] != 0;
    s.touch.buttons = static_cast<TouchSettings::Buttons>(static_cast<int>(v[3]));
    s.touch.size = v[4];
    s.touch.strength = v[5];
    s.touch.right_handed_stick = v[6] != 0;
    s.touch.buzz = v[7] != 0;
    s.automatic = v[8] != 0;
    s.most = static_cast<int>(v[9]);
    s.limit = static_cast<int>(v[10]);
    return s;
}

// Whether the save is gone. It is taken away as a whole and deleted then: should the app end in between, the next look at the
// saves clears ".new" away (save_files.cpp), and the save neither comes back nor stays in half. A phone may be full, so
// nothing is made for it.
bool delete_save(const std::filesystem::path &root, const std::string &name) {
    if (name.empty() || name.front() == '.' || name.find_first_of("/\\") != std::string::npos) return false; // it would lead elsewhere
    const auto held = hold_saves(root);
    std::error_code error;
    if (!std::filesystem::exists(root / name, error)) return !error;
    const std::filesystem::path out = root / ".new";
    std::filesystem::rename(root / name, out, error);
    if (error) return false;
    if (const int folder = open(root.c_str(), O_RDONLY | O_CLOEXEC); folder >= 0) {
        fsync(folder); // the names, before the files go
        close(folder);
    }
    std::filesystem::remove_all(out, error);
    return true;
}

thread_local std::optional<std::unique_lock<std::recursive_mutex>> g_held_saves;

} // namespace

extern "C" {

JNIEXPORT jint JNI_OnLoad(JavaVM *vm, void *) {
    g_vm = vm;
    return JNI_VERSION_1_6;
}

JNIEXPORT void JNICALL Java_eva2_app_Engine_start(JNIEnv *env, jobject self, jstring data, jstring memory_stick, jboolean japanese, jfloatArray settings) {
    if (g_engine == nullptr) g_engine = env->NewGlobalRef(self);
    engine::start(g_app, text(env, data), text(env, memory_stick), japanese != JNI_FALSE, settings_from(env, settings));
}
JNIEXPORT void JNICALL Java_eva2_app_Engine_window(JNIEnv *env, jobject, jobject surface) {
    engine::window(surface != nullptr ? ANativeWindow_fromSurface(env, surface) : nullptr);
}
// width, height, and the holes for the camera as x, y, w, h each; all in dp
JNIEXPORT void JNICALL Java_eva2_app_Engine_place(JNIEnv *env, jobject, jfloat density, jfloatArray given) {
    std::vector<float> v(static_cast<std::size_t>(env->GetArrayLength(given)));
    env->GetFloatArrayRegion(given, 0, static_cast<jsize>(v.size()), v.data());
    Display d;
    d.width = v[0];
    d.height = v[1];
    for (std::size_t i = 2; i + 3 < v.size(); i += 4) d.cutouts.push_back({v[i], v[i + 1], v[i + 2], v[i + 3]});
    engine::place(d, density);
}
JNIEXPORT void JNICALL Java_eva2_app_Engine_run(JNIEnv *, jobject, jboolean on) { engine::run(on); }
JNIEXPORT void JNICALL Java_eva2_app_Engine_set(JNIEnv *env, jobject, jfloatArray settings) { engine::set(settings_from(env, settings)); }
JNIEXPORT void JNICALL Java_eva2_app_Engine_options(JNIEnv *env, jobject, jint rows, jintArray given) {
    std::array<int, Options::kRows> values{};
    env->GetIntArrayRegion(given, 0, std::min(static_cast<jsize>(values.size()), env->GetArrayLength(given)), values.data());
    engine::options(static_cast<std::uint32_t>(rows), values);
}
JNIEXPORT jboolean JNICALL Java_eva2_app_Engine_playing(JNIEnv *, jobject) { return engine::playing(); }
JNIEXPORT void JNICALL Java_eva2_app_Engine_touch(JNIEnv *, jobject, jint id, jint what, jfloat x, jfloat y, jlong time) {
    engine::touch(id, static_cast<TouchPad::Touch>(what), x, y, static_cast<double>(time));
}
JNIEXPORT void JNICALL Java_eva2_app_Engine_gamepad(JNIEnv *, jobject, jint buttons, jint typed, jfloat x, jfloat y) {
    engine::gamepad(static_cast<std::uint32_t>(buttons), static_cast<std::uint32_t>(typed), x, y);
}
JNIEXPORT void JNICALL Java_eva2_app_Engine_answer(JNIEnv *, jobject, jint button) { engine::answer(button); }
JNIEXPORT void JNICALL Java_eva2_app_Engine_choose(JNIEnv *, jobject, jint place) { engine::choose(place); }
JNIEXPORT void JNICALL Java_eva2_app_Engine_trimMemory(JNIEnv *, jobject, jboolean all) { engine::trim_memory(all); }
JNIEXPORT jboolean JNICALL Java_eva2_app_Engine_awaitSaves(JNIEnv *, jobject, jint millis) { return engine::await_saves(millis); }
// true and false come from the same thread
JNIEXPORT void JNICALL Java_eva2_app_Engine_holdSaves(JNIEnv *env, jobject, jstring root, jboolean hold) {
    if (hold) g_held_saves.emplace(hold_saves(text(env, root)));
    else g_held_saves.reset();
}
// 0: done, 1: the phone is full, 2: another reason
JNIEXPORT jint JNICALL Java_eva2_app_Engine_takeSaves(JNIEnv *env, jobject, jstring root, jstring from) {
    const std::error_code error = take_saves(text(env, root), text(env, from));
    return !error ? 0 : no_room(error) ? 1 : 2;
}
JNIEXPORT jboolean JNICALL Java_eva2_app_Engine_deleteSave(JNIEnv *env, jobject, jstring root, jstring name) { return delete_save(text(env, root), text(env, name)); }
JNIEXPORT jstring JNICALL Java_eva2_app_Engine_speed(JNIEnv *env, jobject) { return env->NewStringUTF(engine::speed().c_str()); }

JNIEXPORT jobjectArray JNICALL Java_eva2_app_Engine_words(JNIEnv *env, jobject) {
    const auto &words = TouchPad::words();
    const jobjectArray out = env->NewObjectArray(static_cast<jsize>(words.size()), env->FindClass("java/lang/String"), nullptr);
    for (std::size_t i = 0; i < words.size(); ++i) {
        const jstring word = env->NewStringUTF(std::string(words[i]).c_str());
        env->SetObjectArrayElement(out, static_cast<jsize>(i), word);
        env->DeleteLocalRef(word);
    }
    return out;
}
// places: for each name its corners in the bitmap from 0 to 1, and its size in dp
JNIEXPORT void JNICALL Java_eva2_app_Engine_signs(JNIEnv *env, jobject, jobject bitmap, jobjectArray names, jfloatArray places) {
    AndroidBitmapInfo info{};
    std::vector<std::uint8_t> rgba = pixels_of(env, bitmap, info);
    if (rgba.empty()) return;
    std::vector<std::string> all;
    for (jsize i = 0; i < env->GetArrayLength(names); ++i) {
        const auto name = static_cast<jstring>(env->GetObjectArrayElement(names, i));
        all.push_back(text(env, name));
        env->DeleteLocalRef(name);
    }
    std::vector<float> at(static_cast<std::size_t>(env->GetArrayLength(places)));
    env->GetFloatArrayRegion(places, 0, static_cast<jsize>(at.size()), at.data());
    engine::signs(std::move(rgba), static_cast<int>(info.width), static_cast<int>(info.height), std::move(all), std::move(at));
}
JNIEXPORT void JNICALL Java_eva2_app_Engine_taps(JNIEnv *env, jobject, jobject bitmap) {
    AndroidBitmapInfo info{};
    std::vector<std::uint8_t> rgba = pixels_of(env, bitmap, info);
    if (rgba.empty()) return;
    // Android keeps colours multiplied by their alpha, and the game's pictures are not.
    for (std::size_t i = 0; i < rgba.size(); i += 4u)
        if (const unsigned alpha = rgba[i + 3u]; alpha != 0u && alpha != 255u)
            for (std::size_t c = i; c < i + 3u; ++c) rgba[c] = static_cast<std::uint8_t>(std::min(255u, (rgba[c] * 255u + alpha / 2u) / alpha));
    engine::taps(std::move(rgba), static_cast<int>(info.width), static_cast<int>(info.height));
}

} // extern "C"
