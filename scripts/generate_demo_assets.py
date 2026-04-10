from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "web" / "static" / "demo-assets"
TEMPLATES = ROOT / "templates" / "demo-assets"
OUTPUT.mkdir(parents=True, exist_ok=True)
TEMPLATES.mkdir(parents=True, exist_ok=True)


def font(size: int) -> ImageFont.ImageFont:
    for candidate in ["arial.ttf", "segoeui.ttf", "DejaVuSans.ttf"]:
        try:
            return ImageFont.truetype(candidate, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def label(filename: str, text: str, width: int = 132, height: int = 40, fill: str = "#e9f2ff") -> None:
    image = Image.new("RGB", (width, height), fill)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((0, 0, width - 1, height - 1), radius=10, outline="#486581", width=2)
    draw.text((12, 10), text, fill="#102a43", font=font(20))
    image.save(OUTPUT / filename)
    image.save(TEMPLATES / filename)


def button(filename: str, text: str, width: int = 160, height: int = 54, fill: str = "#ffd166", outline: str = "#cc9a06") -> None:
    image = Image.new("RGB", (width, height), "#ffffff")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((1, 1, width - 2, height - 2), radius=14, fill=fill, outline=outline, width=3)
    draw.text((25, 14), text, fill="#14213d", font=font(22))
    image.save(OUTPUT / filename)
    image.save(TEMPLATES / filename)


def badge(filename: str, text: str, width: int = 180, height: int = 48, fill: str = "#06d6a0", outline: str = "#048a6e") -> None:
    image = Image.new("RGB", (width, height), "#ffffff")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((1, 1, width - 2, height - 2), radius=16, fill=fill, outline=outline, width=3)
    draw.text((18, 11), text, fill="#ffffff", font=font(22))
    image.save(OUTPUT / filename)
    image.save(TEMPLATES / filename)


if __name__ == "__main__":
    label("name-label.png", "Name")
    label("email-label.png", "Email")
    label("city-label.png", "City")
    label("name-ready.png", "Name OK", height=32, fill="#d8f3dc")
    label("email-ready.png", "Email OK", height=32, fill="#d8f3dc")
    label("city-ready.png", "City OK", height=32, fill="#d8f3dc")
    button("submit-button.png", "Submit")
    badge("success-badge.png", "Success", fill="#06d6a0", outline="#048a6e")
    badge("error-badge.png", "Needs Review", fill="#ef476f", outline="#b5173b")
