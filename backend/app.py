"""CaptionKotha local-first subtitle studio backend.

Run: uvicorn backend.app:app --host 127.0.0.1 --port 8765
Everything runs on the user's own machine. No account, no cloud upload.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import threading
import uuid
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

if getattr(sys, "frozen", False):
    ROOT = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    DATA = Path(os.environ.get("CAPTIONKOTHA_DATA") or Path.home() / "CaptionKotha" / "data")
    bundled_bin = ROOT / "bin"
    if bundled_bin.exists():
        os.environ["PATH"] = str(bundled_bin) + os.pathsep + os.environ.get("PATH", "")
else:
    ROOT = Path(__file__).resolve().parent.parent
    DATA = Path(os.environ.get("CAPTIONKOTHA_DATA") or ROOT / "data")
FRONTEND = ROOT / "frontend"
PROJECTS = DATA / "projects"
FONTS = DATA / "fonts"
TEMPLATES_FILE = DATA / "templates.json"
OFFICIAL_FILE = ROOT / "templates" / "official.json"
for folder in (PROJECTS, FONTS):
    folder.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="CaptionKotha", version="0.1.0")
lock = threading.Lock()
jobs: dict[str, dict] = {}


class Style(BaseModel):
    fontFamily: str = "Noto Sans Bengali"
    fontSize: int = Field(default=48, ge=16, le=120)
    primaryColor: str = "#FFFFFF"
    highlightColor: str = "#FFD60A"
    outlineColor: str = "#000000"
    outline: int = Field(default=4, ge=0, le=12)
    shadow: int = Field(default=2, ge=0, le=8)
    backgroundColor: str = "#000000"
    backgroundAlpha: int = Field(default=0, ge=0, le=255)
    position: str = "bottom"
    marginV: int = Field(default=170, ge=0, le=800)
    wordsPerCue: int = Field(default=4, ge=1, le=12)
    animation: str = "highlight"
    uppercase: bool = False
    bold: bool = True


class TemplateIn(BaseModel):
    name: str
    author: str = "Community"
    category: str = "Community"
    visibility: str = "public"
    style: Style


class Cue(BaseModel):
    start: float
    end: float
    text: str
    words: list[dict] = []


class CuesIn(BaseModel):
    cues: list[Cue]


class ExportIn(BaseModel):
    templateId: str = "reels-bold"
    fontId: str | None = None
    format: str = "mp4"
    style: Style | None = None
    musicVolume: float = 0.18


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def save_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def all_templates() -> list[dict]:
    official = load_json(OFFICIAL_FILE, [])
    community = load_json(TEMPLATES_FILE, [])
    return official + community


def find_template(template_id: str) -> dict:
    for template in all_templates():
        if template.get("id") == template_id:
            return template
    raise HTTPException(404, "Template not found")


def project_dir(project_id: str) -> Path:
    if not re.fullmatch(r"[a-f0-9]{12}", project_id):
        raise HTTPException(404, "Project not found")
    folder = PROJECTS / project_id
    if not folder.exists():
        raise HTTPException(404, "Project not found")
    return folder


def run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=3600)


def probe_media(path: Path) -> dict:
    result = run([
        "ffprobe", "-v", "error", "-show_entries",
        "format=duration:stream=codec_type,width,height",
        "-of", "json", str(path),
    ])
    info = {"duration": 0, "width": 1080, "height": 1920, "hasVideo": False}
    try:
        data = json.loads(result.stdout or "{}")
        info["duration"] = float(data.get("format", {}).get("duration") or 0)
        for stream in data.get("streams", []):
            if stream.get("codec_type") == "video":
                info["hasVideo"] = True
                info["width"] = int(stream.get("width") or info["width"])
                info["height"] = int(stream.get("height") or info["height"])
    except Exception:
        pass
    return info


def group_words(words: list[dict], words_per_cue: int = 4) -> list[dict]:
    cues = []
    current: list[dict] = []
    for word in words:
        current.append(word)
        gap = 0
        text = " ".join(w["text"] for w in current)
        if len(current) >= words_per_cue or text.endswith((".", "?", "!", "।")):
            cues.append({
                "start": current[0]["start"],
                "end": current[-1]["end"],
                "text": text,
                "words": current,
            })
            current = []
    if current:
        cues.append({
            "start": current[0]["start"],
            "end": current[-1]["end"],
            "text": " ".join(w["text"] for w in current),
            "words": current,
        })
    return cues


def transcribe(project_id: str, media: Path, language: str, model_name: str, mode: str = "voice") -> None:
    folder = PROJECTS / project_id
    try:
        jobs[project_id] = {"status": "extracting", "message": "Audio read kora hochhe"}
        audio = folder / "audio.wav"
        probe = run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", str(media)])
        if probe.returncode == 0 and not (probe.stdout or "").strip():
            raise RuntimeError("Ei video-te audio track nai. Voice ba gan ache emon video dao.")
        result = run(["ffmpeg", "-y", "-i", str(media), "-map", "0:a:0", "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(audio)])
        if result.returncode != 0 or not audio.exists():
            (folder / "ffmpeg-error.log").write_text((result.stderr or "")[-4000:], encoding="utf-8")
            raise RuntimeError("Audio ber kora jayni. Video-te voice ache kina check koro, tarpor abar try koro.")

        jobs[project_id] = {"status": "transcribing", "message": "Auto subtitle banano hochhe, ektu opekkha koro"}
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise RuntimeError("faster-whisper install nei. pip install -r requirements.txt chalao.") from exc

        cache = os.environ.get("CAPTIONKOTHA_MODEL_CACHE") or None
        model = WhisperModel(model_name, device="auto", compute_type="int8", download_root=cache)
        lang = None if language == "auto" else language
        song = mode == "song"
        if song:
            prompt = "এটি একটি গান। গানের কথা লিখুন।" if language in ("auto", "bn") else "These are song lyrics. Write the sung words."
        else:
            prompt = "এটি বাংলা ভাষার ভিডিও।" if language == "bn" else None
        segments, info = model.transcribe(
            str(audio), language=lang, vad_filter=not song, beam_size=5,
            word_timestamps=True, initial_prompt=prompt,
            condition_on_previous_text=not song,
            no_speech_threshold=0.9 if song else 0.6,
        )
        segments = list(segments)
        # Bangla-first: if auto detect lands outside the supported
        # languages, retry as Bangla instead of giving wrong subtitles.
        if language == "auto" and info.language not in ("bn", "en", "hi"):
            segments, info = model.transcribe(
                str(audio), language="bn", vad_filter=True, beam_size=5,
                word_timestamps=True, initial_prompt="এটি বাংলা ভাষার ভিডিও।",
            )
            segments = list(segments)
        words = []
        for segment in segments:
            if segment.words:
                for word in segment.words:
                    text = word.word.strip()
                    if text:
                        words.append({"text": text, "start": round(word.start, 3), "end": round(word.end, 3)})
            elif segment.text.strip():
                words.append({"text": segment.text.strip(), "start": round(segment.start, 3), "end": round(segment.end, 3)})
        if not words:
            raise RuntimeError("Kotha shona jayni. Audio clear kina check koro.")

        meta = load_json(folder / "project.json", {})
        meta.update({
            "status": "ready",
            "language": info.language,
            "subtitleLanguage": info.language,
            "languageProbability": round(info.language_probability, 3),
            "cues": group_words(words),
        })
        save_json(folder / "project.json", meta)
        jobs[project_id] = {"status": "ready", "message": "Subtitle ready"}
    except Exception as exc:
        jobs[project_id] = {"status": "error", "message": str(exc)}
        meta = load_json(folder / "project.json", {})
        meta["status"] = "error"
        meta["error"] = str(exc)
        save_json(folder / "project.json", meta)


@app.get("/api/health")
def health():
    return {"ok": True, "app": "CaptionKotha", "version": "0.1.0",
            "ffmpeg": bool(shutil.which("ffmpeg"))}


@app.get("/api/templates")
def templates():
    return {"templates": all_templates()}


@app.post("/api/templates")
def create_template(payload: TemplateIn):
    if payload.visibility not in ("public", "private"):
        raise HTTPException(400, "visibility public ba private hote hobe")
    if payload.style.animation not in ("none", "fade", "pop", "highlight", "karaoke"):
        raise HTTPException(400, "animation thik nei")
    if payload.style.position not in ("bottom", "center", "top"):
        raise HTTPException(400, "position thik nei")
    template = {
        "id": "community-" + uuid.uuid4().hex[:10],
        "name": payload.name.strip()[:80] or "My Template",
        "author": payload.author.strip()[:60] or "Community",
        "category": payload.category.strip()[:40] or "Community",
        "visibility": payload.visibility,
        "official": False,
        "style": payload.style.model_dump(),
    }
    with lock:
        community = load_json(TEMPLATES_FILE, [])
        community.insert(0, template)
        save_json(TEMPLATES_FILE, community)
    return {"template": template,
            "message": "Template public gallery-te publish hoyeche" if payload.visibility == "public"
                       else "Template private save hoyeche"}


BUNDLED_FONT_DOWNLOADS = {
    "HindSiliguri-Bold.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/hindsiliguri/HindSiliguri-Bold.ttf",
    "HindSiliguri-SemiBold.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/hindsiliguri/HindSiliguri-SemiBold.ttf",
    "BalooDa2.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/balooda2/BalooDa2%5Bwght%5D.ttf",
    "AnekBangla.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/anekbangla/AnekBangla%5Bwdth%2Cwght%5D.ttf",
    "NotoSansBengali.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/notosansbengali/NotoSansBengali%5Bwdth%2Cwght%5D.ttf",
    # English premium-look caption fonts, all SIL Open Font License.
    "Montserrat.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/montserrat/Montserrat%5Bwght%5D.ttf",
    "Poppins-Bold.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/poppins/Poppins-Bold.ttf",
    "Poppins-ExtraBold.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/poppins/Poppins-ExtraBold.ttf",
    "BebasNeue-Regular.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/bebasneue/BebasNeue-Regular.ttf",
    "Anton-Regular.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/anton/Anton-Regular.ttf",
    "Oswald.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/oswald/Oswald%5Bwght%5D.ttf",
    "Inter.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/inter/Inter%5Bopsz%2Cwght%5D.ttf",
    "Raleway.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/raleway/Raleway%5Bwght%5D.ttf",
    "Archivo.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/archivo/Archivo%5Bwdth%2Cwght%5D.ttf",
    "BarlowCondensed-SemiBold.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/barlowcondensed/BarlowCondensed-SemiBold.ttf",
    "RobotoCondensed.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/robotocondensed/RobotoCondensed%5Bwght%5D.ttf",
    "Manrope.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/manrope/Manrope%5Bwght%5D.ttf",
    "PlusJakartaSans.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/plusjakartasans/PlusJakartaSans%5Bwght%5D.ttf",
    "Sora.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/sora/Sora%5Bwght%5D.ttf",
    "SpaceGrotesk.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/spacegrotesk/SpaceGrotesk%5Bwght%5D.ttf",
    "Lexend.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/lexend/Lexend%5Bwght%5D.ttf",
    "Outfit.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/outfit/Outfit%5Bwght%5D.ttf",
    "DMSans.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/dmsans/DMSans%5Bopsz%2Cwght%5D.ttf",
    "Nunito.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/nunito/Nunito%5Bwght%5D.ttf",
    "Fredoka.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/fredoka/Fredoka%5Bwdth%2Cwght%5D.ttf",
    "PlayfairDisplay.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/playfairdisplay/PlayfairDisplay%5Bwght%5D.ttf",
}


def seed_bundled_fonts() -> list:
    """Install bundled Bangla fonts into the data folder and register them.

    Fonts ship in the packaged app. From source, missing fonts download
    once from Google Fonts, all SIL Open Font License families.
    """
    items = load_json(DATA / "fonts.json", [])
    known = {item.get("file") for item in items}
    bundled = ROOT / "fonts"
    bundled.mkdir(parents=True, exist_ok=True)
    for filename, url in BUNDLED_FONT_DOWNLOADS.items():
        target = bundled / filename
        if not target.exists():
            try:
                import urllib.request
                urllib.request.urlretrieve(url, target)
            except Exception:
                pass
    changed = False
    if bundled.exists():
        for source in sorted(bundled.glob("*.ttf")) + sorted(bundled.glob("*.otf")):
            target = FONTS / source.name
            if not target.exists():
                shutil.copy2(source, target)
            if source.name not in known:
                family = source.stem.replace("-", " ")
                try:
                    from fontTools.ttLib import TTFont
                    font = TTFont(str(source))
                    for record in font["name"].names:
                        if record.nameID == 1:
                            family = record.toUnicode()
                            break
                except Exception:
                    pass
                items.append({
                    "id": "bundled-" + source.stem.lower(),
                    "family": family,
                    "file": source.name,
                    "originalName": source.name,
                    "bundled": True,
                })
                changed = True
    if changed:
        save_json(DATA / "fonts.json", items)
    return items


@app.get("/api/fonts")
def fonts():
    return {"fonts": seed_bundled_fonts()}


@app.get("/api/font-catalog")
def font_catalog():
    """Lipighor free Bangla font catalog, built into the app.

    Lipighor's EULA forbids redistributing its font files, so the app
    ships the catalog and downloads each font from Lipighor itself,
    straight onto the user's own device, when the user chooses it.
    """
    catalog_file = ROOT / "fonts" / "lipighor-free.json"
    items = load_json(catalog_file, []) if catalog_file.exists() else []
    installed = {item.get("family", "").lower() for item in seed_bundled_fonts()}
    for item in items:
        item["installed"] = item.get("family", "").lower() in installed
    return {"fonts": items, "count": len(items)}


class FontInstallIn(BaseModel):
    downloadUrl: str
    name: str = ""


@app.post("/api/fonts/install")
def install_font(payload: FontInstallIn):
    url = payload.downloadUrl.strip()
    if not url.startswith("https://lipighor.com/download/") or not url.endswith(".zip"):
        raise HTTPException(400, "Shudhu Lipighor free font install kora jabe")
    import io
    import urllib.request
    import zipfile
    request = urllib.request.Request(url, headers={"User-Agent": "CaptionKotha"})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            blob = response.read()
    except Exception:
        raise HTTPException(502, "Lipighor theke font download hoyni, internet check koro")
    font_bytes = None
    font_name = ""
    if blob[:2] == b"PK":
        archive = zipfile.ZipFile(io.BytesIO(blob))
        candidates = [n for n in archive.namelist()
                      if n.lower().endswith((".ttf", ".otf")) and "ansi" not in n.lower()]
        if not candidates:
            candidates = [n for n in archive.namelist() if n.lower().endswith((".ttf", ".otf"))]
        if not candidates:
            raise HTTPException(502, "Download-e font file paoa jayni")
        candidates.sort(key=lambda n: ("unicode" not in n.lower(), len(n)))
        font_name = Path(candidates[0]).name
        font_bytes = archive.read(candidates[0])
    elif blob[:4] in (b"\x00\x01\x00\x00", b"OTTO", b"true"):
        font_name = re.sub(r"[^A-Za-z0-9]+", "", payload.name) + ".ttf"
        font_bytes = blob
    else:
        raise HTTPException(502, "Lipighor theke font file aseni")
    font_id = uuid.uuid4().hex[:12]
    suffix = Path(font_name).suffix.lower() or ".ttf"
    target = FONTS / f"{font_id}{suffix}"
    target.write_bytes(font_bytes)
    family = Path(font_name).stem
    try:
        from fontTools.ttLib import TTFont
        font = TTFont(str(target))
        for record in font["name"].names:
            if record.nameID == 1:
                family = record.toUnicode()
                break
    except Exception:
        pass
    item = {"id": font_id, "family": family, "file": target.name,
            "originalName": font_name, "source": "Lipighor free"}
    with lock:
        items = load_json(DATA / "fonts.json", [])
        items.append(item)
        save_json(DATA / "fonts.json", items)
    return {"font": item, "message": f"{family} install hoyeche, ekhon caption-e use korte parba"}


@app.post("/api/fonts")
async def upload_font(file: UploadFile = File(...)):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in (".ttf", ".otf"):
        raise HTTPException(400, "Shudhu TTF ba OTF font upload kora jabe")
    font_id = uuid.uuid4().hex[:12]
    target = FONTS / f"{font_id}{suffix}"
    target.write_bytes(await file.read())
    family = Path(file.filename or "Custom Font").stem
    try:
        from fontTools.ttLib import TTFont
        font = TTFont(str(target))
        for record in font["name"].names:
            if record.nameID == 1:
                family = record.toUnicode()
                break
    except Exception:
        pass
    item = {"id": font_id, "family": family, "file": target.name, "originalName": file.filename}
    with lock:
        items = load_json(DATA / "fonts.json", [])
        items.insert(0, item)
        save_json(DATA / "fonts.json", items)
    return {"font": item}


@app.post("/api/projects")
async def create_project(
    file: UploadFile = File(...),
    language: str = Form("auto"),
    model: str = Form("small"),
    mode: str = Form("voice"),
):
    if language not in ("auto", "bn", "en", "hi"):
        raise HTTPException(400, "language auto, bn, en ba hi hote hobe")
    if model not in ("tiny", "base", "small", "medium"):
        raise HTTPException(400, "model thik nei")
    if mode not in ("voice", "song"):
        raise HTTPException(400, "mode voice ba song hote hobe")
    suffix = Path(file.filename or "video.mp4").suffix.lower() or ".mp4"
    if suffix not in (".mp4", ".mov", ".mkv", ".webm", ".mp3", ".wav", ".m4a", ".ogg"):
        raise HTTPException(400, "Ei file format support kore na")
    project_id = uuid.uuid4().hex[:12]
    folder = PROJECTS / project_id
    folder.mkdir(parents=True)
    media = folder / f"input{suffix}"
    media.write_bytes(await file.read())
    info = probe_media(media)
    meta = {"id": project_id, "name": file.filename, "media": media.name,
            "status": "processing", "cues": [], **info}
    save_json(folder / "project.json", meta)
    jobs[project_id] = {"status": "queued", "message": "Shuru hochhe"}
    threading.Thread(target=transcribe, args=(project_id, media, language, model, mode), daemon=True).start()
    return {"project": meta}


@app.get("/api/projects/{project_id}")
def get_project(project_id: str):
    folder = project_dir(project_id)
    meta = load_json(folder / "project.json", {})
    meta["job"] = jobs.get(project_id, {"status": meta.get("status", "ready")})
    return {"project": meta}


@app.put("/api/projects/{project_id}/cues")
def update_cues(project_id: str, payload: CuesIn):
    folder = project_dir(project_id)
    meta = load_json(folder / "project.json", {})
    meta["cues"] = [cue.model_dump() for cue in payload.cues]
    save_json(folder / "project.json", meta)
    return {"ok": True, "cues": meta["cues"]}


def ass_color(hex_color: str, alpha: int = 0) -> str:
    value = hex_color.lstrip("#")
    if len(value) != 6:
        value = "FFFFFF"
    red, green, blue = value[0:2], value[2:4], value[4:6]
    return f"&H{alpha:02X}{blue}{green}{red}"


def ass_time(seconds: float) -> str:
    seconds = max(0.0, seconds)
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = seconds % 60
    return f"{hours}:{minutes:02d}:{secs:05.2f}"


def srt_time(seconds: float) -> str:
    millis = int(round(max(0.0, seconds) * 1000))
    hours, millis = divmod(millis, 3600000)
    minutes, millis = divmod(millis, 60000)
    secs, millis = divmod(millis, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def clean_ass_text(text: str) -> str:
    return text.replace("\\", "").replace("{", "").replace("}", "").replace("\n", " ").strip()


def build_ass(meta: dict, style: Style, font_family: str) -> str:
    width = int(meta.get("width") or 1080)
    height = int(meta.get("height") or 1920)
    scale = height / 1920
    font_size = max(18, round(style.fontSize * scale * 2))
    alignment = {"bottom": 2, "center": 5, "top": 8}[style.position]
    margin_v = round(style.marginV * scale) if style.position != "center" else 0
    border_style = 3 if style.backgroundAlpha > 0 else 1
    back_alpha = 255 - style.backgroundAlpha
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font_family},{font_size},{ass_color(style.primaryColor)},{ass_color(style.highlightColor)},{ass_color(style.outlineColor)},{ass_color(style.backgroundColor, back_alpha)},{-1 if style.bold else 0},0,0,0,100,100,0,0,{border_style},{style.outline},{style.shadow},{alignment},60,60,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    for cue in meta.get("cues", []):
        words = cue.get("words") or []
        text = cue.get("text", "")
        if style.uppercase:
            text = text.upper()
        if style.animation in ("highlight", "karaoke") and words:
            for index, word in enumerate(words):
                start = word["start"]
                end = words[index + 1]["start"] if index + 1 < len(words) else cue["end"]
                parts = []
                for other_index, other in enumerate(words):
                    raw_word = other.get("text") or other.get("word") or ""
                    word_text = clean_ass_text(raw_word.upper() if style.uppercase else raw_word)
                    if other_index == index:
                        parts.append("{\\c" + ass_color(style.highlightColor) + "\\fscx112\\fscy112}" + word_text +
                                     "{\\c" + ass_color(style.primaryColor) + "\\fscx100\\fscy100}")
                    else:
                        parts.append(word_text)
                lines.append(f"Dialogue: 0,{ass_time(start)},{ass_time(end)},Default,,0,0,0,,{' '.join(parts)}")
        else:
            effect = ""
            if style.animation == "fade":
                effect = "{\\fad(120,120)}"
            elif style.animation == "pop":
                effect = "{\\fscx80\\fscy80\\t(0,140,\\fscx100\\fscy100)}"
            lines.append(
                f"Dialogue: 0,{ass_time(cue['start'])},{ass_time(cue['end'])},Default,,0,0,0,,"
                f"{effect}{clean_ass_text(text)}"
            )
    return "\n".join(lines) + "\n"


def build_srt(meta: dict) -> str:
    blocks = []
    for index, cue in enumerate(meta.get("cues", []), start=1):
        blocks.append(f"{index}\n{srt_time(cue['start'])} --> {srt_time(cue['end'])}\n{cue.get('text','')}\n")
    return "\n".join(blocks)


@app.post("/api/projects/{project_id}/music")
async def upload_music(project_id: str, file: UploadFile = File(...)):
    folder = project_dir(project_id)
    ext = Path(file.filename or "music.mp3").suffix.lower()
    if ext not in (".mp3", ".wav", ".m4a", ".ogg", ".aac"):
        raise HTTPException(400, "Music file mp3, wav, m4a, ogg ba aac hote hobe")
    name = f"music{ext}"
    (folder / name).write_bytes(await file.read())
    meta = load_json(folder / "project.json", {})
    meta["music"] = name
    (folder / "project.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "music": name, "message": "Music add hoyeche. Export-e background music bajbe."}


@app.post("/api/projects/{project_id}/export")
def export_project(project_id: str, payload: ExportIn):
    folder = project_dir(project_id)
    meta = load_json(folder / "project.json", {})
    if not meta.get("cues"):
        raise HTTPException(400, "Subtitle ekhono ready na")
    template = find_template(payload.templateId)
    style = payload.style or Style(**template["style"])
    font_family = style.fontFamily
    fonts_dir = FONTS
    if payload.fontId:
        for item in load_json(DATA / "fonts.json", []):
            if item["id"] == payload.fontId:
                font_family = item["family"]
                break
    ass_path = folder / "subtitles.ass"
    ass_path.write_text(build_ass(meta, style, font_family), encoding="utf-8")
    if payload.format == "ass":
        return {"download": f"/api/projects/{project_id}/files/subtitles.ass"}
    if payload.format == "srt":
        (folder / "subtitles.srt").write_text(build_srt(meta), encoding="utf-8")
        return {"download": f"/api/projects/{project_id}/files/subtitles.srt"}
    if payload.format != "mp4":
        raise HTTPException(400, "format mp4, srt ba ass hote hobe")
    if not meta.get("hasVideo"):
        raise HTTPException(400, "MP4 export-er jonno video file lagbe")
    media = folder / meta["media"]
    output = folder / "captionkotha-output.mp4"
    # Relative paths avoid FFmpeg filter escaping problems.
    music = meta.get("music")
    if music and (folder / music).exists():
        volume = max(0.0, min(1.0, payload.musicVolume))
        cmd = ["ffmpeg", "-y", "-i", media.name, "-stream_loop", "-1", "-i", music,
               "-filter_complex",
               f"[0:v]ass=subtitles.ass:fontsdir={fonts_dir}[v];[1:a]volume={volume}[bg];[0:a][bg]amix=inputs=2:duration=first:dropout_transition=0[a]",
               "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
               "-c:a", "aac", "-shortest", output.name]
    else:
        cmd = ["ffmpeg", "-y", "-i", media.name,
               "-vf", f"ass=subtitles.ass:fontsdir={fonts_dir}",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
               "-c:a", "copy", output.name]
    result = subprocess.run(cmd, cwd=folder, capture_output=True, text=True, timeout=3600)
    if result.returncode != 0:
        raise HTTPException(500, "Video export fail koreche. FFmpeg log check koro.")
    return {"download": f"/api/projects/{project_id}/files/captionkotha-output.mp4"}


@app.get("/api/projects/{project_id}/files/{filename}")
def project_file(project_id: str, filename: str):
    folder = project_dir(project_id)
    if filename not in ("subtitles.ass", "subtitles.srt", "captionkotha-output.mp4") \
            and not filename.startswith("input."):
        raise HTTPException(404, "File not found")
    path = folder / filename
    if not path.exists():
        raise HTTPException(404, "File not found")
    return FileResponse(path, filename=filename)


@app.get("/api/fonts/{font_id}/file")
def font_file(font_id: str):
    for item in load_json(DATA / "fonts.json", []):
        if item["id"] == font_id:
            return FileResponse(FONTS / item["file"], filename=item["file"])
    raise HTTPException(404, "Font not found")


app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")
