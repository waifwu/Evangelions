// Stands for libeva2.so on the Mac: it only writes down what the app asks of the engine. The saves are in saves_stub.cpp.
#include <jni.h>
#include <stdio.h>
#include <string.h>

static char told[1 << 16];
void tell(const char *line) { if (strlen(told) + strlen(line) + 2 < sizeof told) strcat(strcat(told, line), "\n"); }
#define NATIVE(type, name) JNIEXPORT type JNICALL Java_eva2_app_Engine_##name

NATIVE(void, start)(JNIEnv *env, jobject self, jstring data, jstring stick, jint language, jfloatArray settings) {
    char line[64];
    snprintf(line, sizeof line, "start in language %d", (int)language);
    tell(line);
}
NATIVE(void, window)(JNIEnv *env, jobject self, jobject surface) { tell("window"); }
NATIVE(void, place)(JNIEnv *env, jobject self, jfloat density, jfloatArray screen) {
    char line[256];
    jfloat v[18];
    const jsize count = (*env)->GetArrayLength(env, screen) < 18 ? (*env)->GetArrayLength(env, screen) : 18;
    (*env)->GetFloatArrayRegion(env, screen, 0, count, v);
    int at = snprintf(line, sizeof line, "place at %g:", density);
    for (int i = 0; i < count; ++i) at += snprintf(line + at, sizeof line - at, " %.0f", v[i]);
    tell(line);
}
NATIVE(void, trimMemory)(JNIEnv *env, jobject self, jboolean all) { tell(all ? "trim all" : "trim"); }
static char last_size[64];
JNIEXPORT jstring JNICALL Java_ScreensKt_size(JNIEnv *env, jclass type) { return (*env)->NewStringUTF(env, last_size); }
NATIVE(void, set)(JNIEnv *env, jobject self, jfloatArray settings) {
    char line[64];
    jfloat v[11];
    (*env)->GetFloatArrayRegion(env, settings, 0, 11, v);
    snprintf(line, sizeof line, "set muted %d", (int)v[2]);
    tell(line);
    snprintf(last_size, sizeof last_size, "%d automatic %d most %d not %d", (int)v[0], (int)v[8], (int)v[9], (int)v[10]);
}
static int playing;
NATIVE(jboolean, playing)(JNIEnv *env, jobject self) { return playing; }
NATIVE(void, options)(JNIEnv *env, jobject self, jint rows, jintArray values) {
    char line[128];
    jint v[13];
    (*env)->GetIntArrayRegion(env, values, 0, 13, v);
    int at = snprintf(line, sizeof line, "options");
    for (int i = 0; i < 13; ++i) if (rows >> i & 1) at += snprintf(line + at, sizeof line - at, " %d:%d", i, (int)v[i]);
    tell(line);
}
JNIEXPORT void JNICALL Java_ScreensKt_play(JNIEnv *env, jclass type, jboolean on) { playing = on; }
NATIVE(void, touch)(JNIEnv *env, jobject self, jint id, jint what, jfloat x, jfloat y, jlong time) { tell("touch"); }
static int looks;
NATIVE(jstring, speed)(JNIEnv *env, jobject self) { ++looks; return (*env)->NewStringUTF(env, "speed"); }
JNIEXPORT jint JNICALL Java_ScreensKt_looks(JNIEnv *env, jclass type) { return looks; }
NATIVE(void, signs)(JNIEnv *env, jobject self, jobject bitmap, jobjectArray names, jfloatArray places) { tell("signs"); }
NATIVE(jobjectArray, words)(JNIEnv *env, jobject self) { return (*env)->NewObjectArray(env, 1, (*env)->FindClass(env, "java/lang/String"), (*env)->NewStringUTF(env, "L")); }
NATIVE(void, taps)(JNIEnv *env, jobject self, jobject bitmap) { tell("taps"); }
NATIVE(void, run)(JNIEnv *env, jobject self, jboolean on) { tell(on ? "run" : "stand"); }
NATIVE(void, answer)(JNIEnv *env, jobject self, jint button) {
    char line[64];
    snprintf(line, sizeof line, "answer %d", (int)button);
    tell(line);
}
NATIVE(void, choose)(JNIEnv *env, jobject self, jint place) {
    char line[64];
    snprintf(line, sizeof line, "choose %d", (int)place);
    tell(line);
}
NATIVE(void, gamepad)(JNIEnv *env, jobject self, jint buttons, jint typed, jfloat x, jfloat y) {
    char line[64];
    snprintf(line, sizeof line, "pad %x typed %x stick %.1f %.1f", (unsigned)buttons, (unsigned)typed, x, y);
    tell(line);
}
// For the test: what was asked since the last time
JNIEXPORT jstring JNICALL Java_ScreensKt_told(JNIEnv *env, jclass type) {
    jstring out = (*env)->NewStringUTF(env, told);
    told[0] = 0;
    return out;
}
