"""Generate the CaptionKotha logo and app icons.

Dark navy rounded square, white Bangla letter, yellow caption bar.
Run by the build so icon files never need to live in git.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent


def make() -> Image.Image:
    size = 1024
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([32, 32, size - 32, size - 32], radius=220, fill=(11, 18, 32, 255))
    draw.rounded_rectangle([32, 32, size - 32, size - 32], radius=220, outline=(255, 214, 10, 255), width=14)
    font_path = ROOT / "fonts" / "HindSiliguri-Bold.ttf"
    if not font_path.exists():
        import urllib.request
        font_path.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(
            "https://raw.githubusercontent.com/google/fonts/main/ofl/hindsiliguri/HindSiliguri-Bold.ttf",
            font_path,
        )
    font = ImageFont.truetype(str(font_path), 430)
    draw.text((size / 2, 400), "ক", font=font, fill=(255, 255, 255, 255), anchor="mm")
    draw.rounded_rectangle([212, 660, 812, 716], radius=28, fill=(255, 214, 10, 255))
    draw.rounded_rectangle([312, 748, 712, 796], radius=24, fill=(255, 255, 255, 255))
    return img


if __name__ == "__main__":
    icon = make()
    assets = ROOT / "assets"
    assets.mkdir(exist_ok=True)
    icon.save(assets / "icon.png")
    icon.save(assets / "icon.ico", sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
    mipmap = ROOT / "android/app/src/main/res/mipmap-xxxhdpi"
    mipmap.mkdir(parents=True, exist_ok=True)
    icon.resize((192, 192)).save(mipmap / "ic_launcher.png")
    icon.resize((64, 64)).save(ROOT / "frontend/favicon.png")
    print("CaptionKotha icon ready")
