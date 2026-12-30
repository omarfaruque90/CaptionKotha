"""Build a packaged CaptionKotha app with PyInstaller.

Usage: python build_app.py
Output: dist/CaptionKotha/ (or dist/CaptionKotha.exe on Windows one-file mode is avoided
so startup stays fast and the installer can ship the folder).
"""
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sep = ";" if platform.system() == "Windows" else ":"


def add_data(source: str, target: str) -> str:
    return f"{ROOT / source}{sep}{target}"


def main() -> None:
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise SystemExit("FFmpeg ar ffprobe PATH-e lagbe build-er jonno.")
    bin_dir = ROOT / "build-bin"
    bin_dir.mkdir(exist_ok=True)
    for tool in (ffmpeg, ffprobe):
        shutil.copy2(tool, bin_dir / Path(tool).name)

    subprocess.run([sys.executable, str(ROOT / "assets" / "make_icon.py")], check=True)
    icon = ROOT / "assets" / ("icon.ico" if platform.system() == "Windows" else "icon.png")
    if not icon.exists() or icon.stat().st_size == 0:
        raise SystemExit(f"Icon file nai: {icon}")
    print("Icon:", icon, icon.stat().st_size)

    cmd = [
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
        "--name", "CaptionKotha", "--windowed",
        "--icon", str(icon),
        "--collect-all", "webview",
        "--add-data", add_data("frontend", "frontend"),
        "--add-data", add_data("templates", "templates"),
        "--add-data", add_data("fonts", "fonts"),
        "--add-data", add_data("build-bin", "bin"),
        "--collect-all", "faster_whisper",
        "--collect-all", "ctranslate2",
        "--collect-all", "tokenizers",
        "--hidden-import", "uvicorn.logging",
        "--hidden-import", "uvicorn.loops.auto",
        "--hidden-import", "uvicorn.protocols.http.auto",
        "--hidden-import", "uvicorn.protocols.websockets.auto",
        "--hidden-import", "uvicorn.lifespan.on",
        str(ROOT / "launcher.py"),
    ]
    print(" ".join(cmd))
    subprocess.run(cmd, check=True, cwd=ROOT)
    print("Build ready:", ROOT / "dist" / "CaptionKotha")


if __name__ == "__main__":
    main()
