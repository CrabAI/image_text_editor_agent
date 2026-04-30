from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PIL import ImageFont


FONT_EXTENSIONS = {".ttf", ".otf", ".ttc"}


@dataclass(frozen=True)
class FontOption:
    name: str
    path: Path


def list_fonts(fonts_dir: Path) -> list[FontOption]:
    """Return font files available to the app, sorted for stable UI display."""
    if not fonts_dir.exists():
        return []

    fonts = [
        FontOption(name=path.name, path=path)
        for path in fonts_dir.iterdir()
        if path.is_file() and path.suffix.lower() in FONT_EXTENSIONS
    ]
    return sorted(fonts, key=lambda item: item.name.lower())


def load_font(font_path: Path, size: int) -> ImageFont.FreeTypeFont:
    """Load a TrueType/OpenType font with a clear error if it cannot be used."""
    try:
        return ImageFont.truetype(str(font_path), size=size)
    except OSError as exc:
        raise ValueError(f"폰트를 읽을 수 없습니다: {font_path.name}") from exc

