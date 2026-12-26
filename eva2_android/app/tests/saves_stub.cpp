// What native/jni.cpp does with the saves, with the real native/save_files.cpp behind it
#include "../../native/save_files.hpp"

#include <jni.h>

#include <optional>

extern "C" void tell(const char *line);

namespace {
thread_local std::optional<std::unique_lock<std::recursive_mutex>> g_held;

std::string text(JNIEnv *env, jstring from) {
    const char *chars = env->GetStringUTFChars(from, nullptr);
    std::string out = chars;
    env->ReleaseStringUTFChars(from, chars);
    return out;
}
} // namespace

extern "C" {

JNIEXPORT void JNICALL Java_eva2_app_Engine_holdSaves(JNIEnv *env, jobject, jstring root, jboolean hold) {
    if (hold) g_held.emplace(eva2::hold_saves(text(env, root)));
    else g_held.reset();
}
JNIEXPORT jboolean JNICALL Java_eva2_app_Engine_awaitSaves(JNIEnv *, jobject, jint millis) {
    tell("await");
    return eva2::await_saves(std::chrono::milliseconds(millis));
}
JNIEXPORT jboolean JNICALL Java_eva2_app_Engine_deleteSave(JNIEnv *env, jobject, jstring root, jstring name) {
    const std::filesystem::path saves = text(env, root);
    const auto held = eva2::hold_saves(saves);
    std::error_code error;
    std::filesystem::remove_all(saves / text(env, name), error);
    return !error;
}
JNIEXPORT jint JNICALL Java_eva2_app_Engine_takeSaves(JNIEnv *env, jobject, jstring root, jstring from) {
    const std::error_code error = eva2::take_saves(text(env, root), text(env, from));
    return !error ? 0 : eva2::no_room(error) ? 1 : 2;
}

} // extern "C"
