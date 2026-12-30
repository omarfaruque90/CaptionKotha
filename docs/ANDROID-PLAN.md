# CaptionKotha Android App Plan

Goal: people with no PC or laptop can make captions entirely on an Android phone, free and offline after a one-time model download.

## Recommended stack

- Kotlin + Jetpack Compose, native Android app
- whisper.cpp through JNI for on-device speech recognition, offline, no server cost
- Android MediaExtractor and MediaCodec to pull 16 kHz mono audio from video
- AndroidX Media3 Transformer for hardware-accelerated video export with caption overlay
- Same template JSON format as the desktop app, so templates work everywhere
- WorkManager for long transcription and export jobs in the background

FFmpegKit is retired, so the app should not depend on it. Media3 Transformer is the maintained Android path for export.

## Models

Models download once inside the app, the APK itself stays small.

- Fast: whisper tiny, about 44 MB quantized, for weak phones
- Balanced: whisper base, about 82 MB quantized, default
- Best Bangla: whisper small, about 181 to 264 MB quantized, for stronger phones

Bangla accuracy is the main risk. The first milestone must test real Bangla voice on a mid-range phone before promising quality.

## User flow

1. Open app, pick a video from gallery or share a video into CaptionKotha
2. Choose language: auto, Bangla, English, Hindi
3. Caption is made on the phone, word by word timing
4. Pick a template, or upload own font from phone storage
5. Fix wrong words in the editor, preview on the video
6. Export MP4 with captions burned in, or SRT and ASS files
7. Share straight to Facebook, TikTok, YouTube, or save to gallery

## Phases

### Phase 1, proof
- Android project, gallery picker, audio extraction
- whisper.cpp running on phone with base model
- Real Bangla, English, Hindi voice test on a mid-range phone
- Plain caption list with timing

### Phase 2, usable app
- Video preview with live caption overlay
- 10 official templates, same JSON as desktop
- Custom font upload from phone
- Caption editor
- MP4, SRT, ASS export through Media3 Transformer
- Background processing with progress notification

### Phase 3, release
- Signed APK on GitHub Releases, free download
- Community template gallery connected to the online registry
- Play Store release when Omar opens a developer account
- Crash reporting only with user permission, no video ever uploaded

## Limits to be honest about

- Weak phones will be slow with the small model, base stays the default
- Long videos take time and battery, background job with progress is required
- First use needs internet once for the model download
- iPhone needs a separate build later, Android first because most creators here use Android

## Why not only a website

The online web version helps everyone with a browser, but it needs a paid server forever and uploads user video. The Android app is free to run, private, and works offline. Both can exist: web for instant use, app for regular creators, desktop for PC users.
