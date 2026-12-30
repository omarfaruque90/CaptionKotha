# Architecture

- Frontend: static HTML, CSS, JavaScript served by the backend. No build step, so anyone can run it.
- Backend: Python FastAPI.
- Speech: faster-whisper, local CPU or GPU, word timestamps.
- Media: FFmpeg and ffprobe for audio extraction and burned-in MP4 export.
- Subtitle styling: ASS generated from the native template JSON, rendered by libass through FFmpeg with a custom fonts directory.
- Storage: local files under `data/` for MVP. Templates are JSON, fonts are files, projects are folders.
- Template format: plain JSON data only. No executable code in templates, so community templates are safe to share.

## Flow
Upload media, extract audio, transcribe with word timing, group words into cues, preview with template and font, edit cues, export MP4, SRT, or ASS.

## Security notes
- Uploaded font and media files are stored locally and never executed.
- Template JSON is validated against a fixed schema.
- Paid or copyrighted templates must not be published to the public gallery. Public templates need a free licence or the creator's own work.
