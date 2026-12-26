// Stands for libeva2.so on the Mac: it only writes down what the app asks of the engine.
#include <jni.h>
#include <stdio.h>
#include <string.h>

static char told[1 << 16];
static void tell(const char *line) { if (strlen(told) + strlen(line) + 2 < sizeof told) strcat(strcat(told, line), "\n"); }
#define NATIVE(type, name) JNIEXPORT type JNICALL Java_eva2_app_Engine_##name

NATIVE(void, start)(JNIEnv *env, jobject self, jstring data, jstring stick, jfloatArray settings) { tell("start"); }
NATIVE(void, window)(JNIEnv *env, jobject self, jobject surface) { tell("window"); }
NATIVE(void, place)(JNIEnv *env, jobject self, jfloat density, jfloatArray screen) { tell("place"); }
NATIVE(void, set)(JNIEnv *env, jobject self, jfloatArray settings) {
    char line[64];
    jfloat v[9];
    (*env)->GetFloatArrayRegion(env, settings, 0, 9, v);
    snprintf(line, sizeof line, "set muted %d", (int)v[2]);
    tell(line);
}
NATIVE(void, touch)(JNIEnv *env, jobject self, jint id, jint what, jfloat x, jfloat y, jlong time) { tell("touch"); }
NATIVE(jstring, speed)(JNIEnv *env, jobject self) { return (*env)->NewStringUTF(env, "speed"); }
NATIVE(void, signs)(JNIEnv *env, jobject self, jobject bitmap, jobjectArray names, jfloatArray places) { tell("signs"); }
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
