package dev.captionkotha

import android.app.Activity
import android.content.Intent
import android.media.MediaCodec
import android.media.MediaExtractor
import android.media.MediaFormat
import android.net.Uri
import android.os.Bundle
import android.view.Gravity
import android.widget.ArrayAdapter
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.Spinner
import android.widget.TextView
import java.io.File
import java.net.URL
import kotlin.concurrent.thread

class MainActivity : Activity() {
    private lateinit var status: TextView
    private lateinit var output: TextView
    private lateinit var languageSpinner: Spinner
    private var mediaUri: Uri? = null
    private var srtText: String = ""

    private val modelFile: File
        get() = File(filesDir, "ggml-base-q8_0.bin")

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(48, 64, 48, 48)
            setBackgroundColor(0xFF0B1220.toInt())
        }
        fun title(text: String, size: Float) = TextView(this).apply {
            this.text = text
            textSize = size
            setTextColor(0xFFFFFFFF.toInt())
        }
        root.addView(title("CaptionKotha", 30f))
        root.addView(title("Bangla-first auto subtitle, phone-ei sob hobe", 15f))

        val pick = Button(this).apply { text = "1. Video select koro" }
        pick.setOnClickListener {
            val intent = Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
                type = "*/*"
                putExtra(Intent.EXTRA_MIME_TYPES, arrayOf("video/*", "audio/*"))
                addCategory(Intent.CATEGORY_OPENABLE)
            }
            startActivityForResult(intent, 10)
        }
        root.addView(pick)

        root.addView(title("Voice-er bhasha", 15f))
        languageSpinner = Spinner(this)
        languageSpinner.adapter = ArrayAdapter(
            this,
            android.R.layout.simple_spinner_dropdown_item,
            listOf("Auto detect", "বাংলা", "English", "Hindi")
        )
        root.addView(languageSpinner)

        val start = Button(this).apply { text = "2. Auto subtitle banau" }
        start.setOnClickListener { startTranscribe() }
        root.addView(start)

        val share = Button(this).apply { text = "3. SRT share koro" }
        share.setOnClickListener {
            if (srtText.isBlank()) {
                setStatus("Age subtitle banau, tarpor share koro.")
                return@setOnClickListener
            }
            val intent = Intent(Intent.ACTION_SEND).apply {
                type = "text/plain"
                putExtra(Intent.EXTRA_SUBJECT, "CaptionKotha subtitles")
                putExtra(Intent.EXTRA_TEXT, srtText)
            }
            startActivity(Intent.createChooser(intent, "SRT share koro"))
        }
        root.addView(share)

        status = title("Video select koro. Prothombar Bangla model download hobe, pray 82 MB.", 15f)
        root.addView(status)

        output = title("", 17f).apply { gravity = Gravity.START }
        val scroll = ScrollView(this)
        scroll.addView(output)
        root.addView(scroll)

        setContentView(root)

        if (intent?.action == Intent.ACTION_SEND) {
            mediaUri = intent.getParcelableExtra(Intent.EXTRA_STREAM)
            if (mediaUri != null) setStatus("Video peyechi. Ebar Auto subtitle banau chap dao.")
        }
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == 10 && resultCode == RESULT_OK) {
            mediaUri = data?.data
            setStatus("Video select hoyeche. Ebar Auto subtitle banau chap dao.")
        }
    }

    private fun setStatus(text: String) {
        runOnUiThread { status.text = text }
    }

    private fun selectedLanguage(): String = when (languageSpinner.selectedItemPosition) {
        1 -> "bn"
        2 -> "en"
        3 -> "hi"
        else -> ""
    }

    private fun startTranscribe() {
        val uri = mediaUri
        if (uri == null) {
            setStatus("Age video ba audio select koro.")
            return
        }
        thread {
            try {
                ensureModel()
                setStatus("Audio read kora hochhe...")
                val pcm = decodeTo16kMono(uri)
                setStatus("Voice detect kore subtitle banano hochhe, ektu opekkha koro...")
                if (!Whisper.nativeInit(modelFile.absolutePath)) {
                    throw RuntimeException("Model load hoyni.")
                }
                val raw = Whisper.nativeTranscribe(pcm, selectedLanguage())
                val cues = raw.lines().filter { it.contains("|") }.map { line ->
                    val parts = line.split("|", limit = 3)
                    Triple(parts[0].toDouble(), parts[1].toDouble(), parts[2].trim())
                }.filter { it.third.isNotEmpty() }
                if (cues.isEmpty()) throw RuntimeException("Kotha shona jayni. Audio clear kina check koro.")
                srtText = cues.mapIndexed { index, cue ->
                    "${index + 1}\n${srtTime(cue.first)} --> ${srtTime(cue.second)}\n${cue.third}\n"
                }.joinToString("\n")
                runOnUiThread {
                    output.text = cues.joinToString("\n\n") { it.third }
                    status.text = "Subtitle ready. SRT share korte paro."
                }
            } catch (e: Exception) {
                setStatus("Problem: ${e.message}")
            }
        }
    }

    private fun ensureModel() {
        if (modelFile.exists() && modelFile.length() > 10_000_000) return
        setStatus("Bangla model download hochhe, pray 82 MB. Ekbar-i lagbe...")
        val url = URL("https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base-q8_0.bin")
        url.openStream().use { input ->
            modelFile.outputStream().use { output -> input.copyTo(output) }
        }
    }

    private fun decodeTo16kMono(uri: Uri): FloatArray {
        val extractor = MediaExtractor()
        extractor.setDataSource(this, uri, null)
        var track = -1
        var format: MediaFormat? = null
        for (i in 0 until extractor.trackCount) {
            val f = extractor.getTrackFormat(i)
            if (f.getString(MediaFormat.KEY_MIME)?.startsWith("audio/") == true) {
                track = i
                format = f
                break
            }
        }
        if (track < 0 || format == null) throw RuntimeException("Audio track paoa jayni.")
        extractor.selectTrack(track)
        val mime = format.getString(MediaFormat.KEY_MIME)!!
        val sampleRate = format.getInteger(MediaFormat.KEY_SAMPLE_RATE)
        val channels = format.getInteger(MediaFormat.KEY_CHANNEL_COUNT)
        val codec = MediaCodec.createDecoderByType(mime)
        codec.configure(format, null, null, 0)
        codec.start()

        val samples = ArrayList<Float>()
        val info = MediaCodec.BufferInfo()
        var inputDone = false
        var outputDone = false
        while (!outputDone) {
            if (!inputDone) {
                val inputIndex = codec.dequeueInputBuffer(10_000)
                if (inputIndex >= 0) {
                    val buffer = codec.getInputBuffer(inputIndex)!!
                    val size = extractor.readSampleData(buffer, 0)
                    if (size < 0) {
                        codec.queueInputBuffer(inputIndex, 0, 0, 0, MediaCodec.BUFFER_FLAG_END_OF_STREAM)
                        inputDone = true
                    } else {
                        codec.queueInputBuffer(inputIndex, 0, size, extractor.sampleTime, 0)
                        extractor.advance()
                    }
                }
            }
            val outputIndex = codec.dequeueOutputBuffer(info, 10_000)
            if (outputIndex >= 0) {
                val buffer = codec.getOutputBuffer(outputIndex)!!
                buffer.position(info.offset)
                buffer.limit(info.offset + info.size)
                val shorts = ShortArray(info.size / 2)
                buffer.asShortBuffer().get(shorts)
                var i = 0
                while (i + channels <= shorts.size) {
                    var sum = 0f
                    for (c in 0 until channels) sum += shorts[i + c] / 32768f
                    samples.add(sum / channels)
                    i += channels
                }
                codec.releaseOutputBuffer(outputIndex, false)
                if (info.flags and MediaCodec.BUFFER_FLAG_END_OF_STREAM != 0) outputDone = true
            }
        }
        codec.stop()
        codec.release()
        extractor.release()

        if (sampleRate == 16000) return samples.toFloatArray()
        val ratio = sampleRate / 16000.0
        val outLength = (samples.size / ratio).toInt()
        return FloatArray(outLength) { index ->
            val pos = index * ratio
            val low = pos.toInt().coerceIn(0, samples.size - 1)
            val high = (low + 1).coerceAtMost(samples.size - 1)
            val frac = (pos - low).toFloat()
            samples[low] * (1 - frac) + samples[high] * frac
        }
    }

    private fun srtTime(seconds: Double): String {
        val millis = (seconds * 1000).toLong()
        val h = millis / 3600000
        val m = (millis % 3600000) / 60000
        val s = (millis % 60000) / 1000
        val ms = millis % 1000
        return "%02d:%02d:%02d,%03d".format(h, m, s, ms)
    }
}

private fun List<Float>.toFloatArray(): FloatArray {
    val result = FloatArray(size)
    for (i in indices) result[i] = this[i]
    return result
}
