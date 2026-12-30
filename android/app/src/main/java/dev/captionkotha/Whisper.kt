package dev.captionkotha

object Whisper {
    init {
        System.loadLibrary("captionkotha")
    }

    external fun nativeInit(modelPath: String): Boolean
    external fun nativeTranscribe(pcm: FloatArray, language: String): String
}
