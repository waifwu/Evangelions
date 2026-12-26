// The Kotlin side of this is Engine.kt.
#include "engine.hpp"

#include <android/bitmap.h>
#include <android/native_window_jni.h>
#include <jni.h>

#include <algorithm>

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
    template <typename... Values>
    static void tell(const char *name, const char *signature, Values... values) {
        JNIEnv *env = here();
        const jclass type = env->GetObjectClass(g_engine);
        env->CallVoidMethod(g_engine, env->GetMethodID(type, name, signature), values...);
        if (env->ExceptionCheck()) env->ExceptionDescribe(), env->ExceptionClear();
        env->DeleteLocalRef(type);
    }
    // The game's texts are UTF-8, which NewStringUTF only takes in Java's own variety.
    static void tell_text(const char *name, const std::string &text, bool question = false, bool no = false, bool flags = false) {
        JNIEnv *env = here();
        const jbyteArray bytes = env->NewByteArray(static_cast<jsize>(text.size()));
        env->SetByteArrayRegion(bytes, 0, static_cast<jsize>(text.size()), reinterpret_cast<const jbyte *>(text.data()));
        if (flags) tell(name, "([BZZ)V", bytes, static_cast<jboolean>(question), static_cast<jboolean>(no));
        else tell(name, "([B)V", bytes);
        env->DeleteLocalRef(bytes);
    }

public:
    void message(const std::string &text, bool question, bool no) override { tell_text("onMessage", text, question, no, true); }
    void saves(const std::string &json) override { tell_text("onSaves", json); }
    void unlocked(const std::string &lines) override { tell_text("onUnlocked", lines); }
    void stopped(const std::string &reason) override { tell_text("onStopped", reason); }
    void settings() override { tell("onSettings", "()V"); }
    void buzz() override { tell("onBuzz", "()V"); }
    void scale(int now) override { tell("onScale", "(I)V", static_cast<jint>(now)); }
    void save_failed(bool no_room) override { tell("onSaveFailed", "(Z)V", static_cast<jboolean>(no_room)); }
} g_app;

std::string text(JNIEnv *env, jstring from) {
    const char *chars = env->GetStringUTFChars(from, nullptr);
    std::string out = chars;
    env->ReleaseStringUTFChars(from, chars);
    return out;
}

engine::Settings settings_from(JNIEnv *env, jfloatArray given) {
    float v[9]{};
    env->GetFloatArrayRegion(given, 0, 9, v);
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
    return s;
}

} // namespace

extern "C" {

JNIEXPORT jint JNI_OnLoad(JavaVM *vm, void *) {
    g_vm = vm;
    return JNI_VERSION_1_6;
}

JNIEXPORT void JNICALL Java_eva2_app_Engine_start(JNIEnv *env, jobject self, jstring data, jstring memory_stick, jfloatArray settings) {
    if (g_engine == nullptr) g_engine = env->NewGlobalRef(self);
    engine::start(g_app, text(env, data), text(env, memory_stick), settings_from(env, settings));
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
JNIEXPORT void JNICALL Java_eva2_app_Engine_touch(JNIEnv *, jobject, jint id, jint what, jfloat x, jfloat y, jlong time) {
    engine::touch(id, static_cast<TouchPad::Touch>(what), x, y, static_cast<double>(time));
}
JNIEXPORT void JNICALL Java_eva2_app_Engine_gamepad(JNIEnv *, jobject, jint buttons, jint typed, jfloat x, jfloat y) {
    engine::gamepad(static_cast<std::uint32_t>(buttons), static_cast<std::uint32_t>(typed), x, y);
}
JNIEXPORT void JNICALL Java_eva2_app_Engine_answer(JNIEnv *, jobject, jint button) { engine::answer(button); }
JNIEXPORT void JNICALL Java_eva2_app_Engine_choose(JNIEnv *, jobject, jint place) { engine::choose(place); }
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
    for (jsize i = 0; i < env->GetArrayLength(names); ++i) all.push_back(text(env, static_cast<jstring>(env->GetObjectArrayElement(names, i))));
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
