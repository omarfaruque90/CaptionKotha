#include <jni.h>
#include <string>
#include <vector>
#include "whisper.h"

static whisper_context *g_ctx = nullptr;

extern "C" JNIEXPORT jboolean JNICALL
Java_dev_captionkotha_Whisper_nativeInit(JNIEnv *env, jobject, jstring modelPath) {
    const char *path = env->GetStringUTFChars(modelPath, nullptr);
    whisper_context_params params = whisper_context_default_params();
    params.use_gpu = false;
    g_ctx = whisper_init_from_file_with_params(path, params);
    env->ReleaseStringUTFChars(modelPath, path);
    return g_ctx != nullptr;
}

extern "C" JNIEXPORT jstring JNICALL
Java_dev_captionkotha_Whisper_nativeTranscribe(JNIEnv *env, jobject, jfloatArray pcm, jstring language) {
    if (!g_ctx) return env->NewStringUTF("");
    jsize count = env->GetArrayLength(pcm);
    std::vector<float> samples(count);
    env->GetFloatArrayRegion(pcm, 0, count, samples.data());
    const char *lang = env->GetStringUTFChars(language, nullptr);

    whisper_full_params params = whisper_full_default_params(WHISPER_SAMPLING_GREEDY);
    params.n_threads = 4;
    params.translate = false;
    params.language = (lang && lang[0]) ? lang : nullptr;
    params.detect_language = !(lang && lang[0]);
    params.token_timestamps = true;
    params.print_progress = false;
    params.print_realtime = false;
    params.print_timestamps = false;

    int result = whisper_full(g_ctx, params, samples.data(), (int)samples.size());
    env->ReleaseStringUTFChars(language, lang);
    if (result != 0) return env->NewStringUTF("");

    std::string out;
    int segments = whisper_full_n_segments(g_ctx);
    for (int i = 0; i < segments; i++) {
        int64_t t0 = whisper_full_get_segment_t0(g_ctx, i);
        int64_t t1 = whisper_full_get_segment_t1(g_ctx, i);
        const char *text = whisper_full_get_segment_text(g_ctx, i);
        out += std::to_string(t0 / 100.0) + "|" + std::to_string(t1 / 100.0) + "|" + (text ? text : "") + "\n";
    }
    return env->NewStringUTF(out.c_str());
}
