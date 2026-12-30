# CaptionKotha

**Open Source AI Subtitle Studio for Creators**

Drop a video. Get beautiful subtitles in any language, with your own font and template.

CaptionKotha is free, local-first subtitle software for content creators. Upload a video, it reads the audio and creates subtitles automatically. Choose a ready template, upload your own font, fix any wrong words, and export a ready MP4, SRT, or ASS file. No account. No watermark. Your video never leaves your computer.

## Features

- Automatic subtitles with word-by-word timing
- Bangla-first for Bangladesh creators: auto voice language detection, subtitle in the detected voice language, best Bangla quality selected by default
- Bangla, English, and Hindi voice support
- 10 official subtitle templates
- Community template gallery, publish your template publicly so anyone can use it
- Upload your own TTF or OTF font
- Word highlight, karaoke, pop, and fade animations
- Subtitle editor
- Export MP4 with burned-in subtitles, SRT, and styled ASS
- MIT licence, free for everyone

## Download and install

For normal users, go to the [Releases](https://github.com/omarfaruque90/CaptionKotha/releases) page:

- **Windows:** download `CaptionKotha-Setup.exe`, double-click, install, then open CaptionKotha from the desktop shortcut. No Python or FFmpeg install needed.
- **macOS and Linux:** download the zip for your system, unzip, and run the CaptionKotha app inside.

The first transcription downloads the selected Whisper model once.

### Use from a phone

Start CaptionKotha on a computer, keep the phone on the same Wi-Fi, and open the phone address printed in the app window, for example `http://192.168.1.10:8765`, in the phone browser. Upload, templates, fonts, editing, and export all work from the phone, while processing stays on the computer. Only use this on a Wi-Fi network you trust.

## Run from source

You need Python 3.10 or newer and FFmpeg installed.

```bash
git clone https://github.com/omarfaruque90/CaptionKotha.git
cd CaptionKotha
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn backend.app:app --host 127.0.0.1 --port 8765
```

Then open http://127.0.0.1:8765 in your browser.

Windows PowerShell: activate with `.venv\Scripts\Activate.ps1`.

The first transcription downloads the selected Whisper model. Bangla works best with the `small` model or larger.

## Docker

```bash
docker compose up --build
```

Then open http://127.0.0.1:8765

## Templates

A template is plain JSON design data: font, colours, position, animation, and words per line. No executable code. Anyone can create a template in the studio and publish it to the public gallery, or keep it private.

Please only publish templates you made yourself or templates with a free licence. Do not publish paid or copyrighted third-party templates or fonts.

## Roadmap

- Online template registry with moderation, ratings, and creator profiles
- Translation and dual subtitles
- Speaker detection for podcasts
- Reference video to template draft
- Adobe export plugin for After Effects and Premiere Pro designers
- Simple MOGRT import
- Batch processing and Windows installer

## Licence

MIT. See [LICENSE](LICENSE).
