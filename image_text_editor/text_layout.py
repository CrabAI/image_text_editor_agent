from __future__ import annotations

from dataclasses import dataclass

from PIL import ImageDraw, ImageFont


@dataclass(frozen=True)
class TextBox:
    x: int
    y: int
    width: int
    height: int


@dataclass(frozen=True)
class TextStyle:
    fill: tuple[int, int, int, int]
    align: str = "left"
    line_spacing: int = 4


def wrap_text_to_width(
    text: str,
    font: ImageFont.FreeTypeFont,
    max_width: int,
    draw: ImageDraw.ImageDraw,
) -> list[str]:
    """Wrap text by measuring rendered pixel width.

    Korean text often has no spaces, so this routine falls back to character-level
    wrapping when a single token is wider than the selected box.
    """
    lines: list[str] = []
    for paragraph in text.splitlines() or [""]:
        if not paragraph:
            lines.append("")
            continue

        current = ""
        tokens = paragraph.split(" ")
        for token_index, token in enumerate(tokens):
            candidate = token if not current else f"{current} {token}"
            if _text_width(candidate, font, draw) <= max_width:
                current = candidate
                continue

            if current:
                lines.append(current)
                current = ""

            if _text_width(token, font, draw) <= max_width:
                current = token
                continue

            chunk = ""
            for char in token:
                next_chunk = f"{chunk}{char}"
                if chunk and _text_width(next_chunk, font, draw) > max_width:
                    lines.append(chunk)
                    chunk = char
                else:
                    chunk = next_chunk
            current = chunk

            if token_index < len(tokens) - 1 and current:
                with_space = f"{current} "
                if _text_width(with_space, font, draw) <= max_width:
                    current = with_space.rstrip()

        lines.append(current)
    return lines


def draw_text_in_box(
    draw: ImageDraw.ImageDraw,
    box: TextBox,
    text: str,
    font: ImageFont.FreeTypeFont,
    style: TextStyle,
) -> None:
    """Draw wrapped text inside a selected box, clipping by line count."""
    padding = 8
    max_width = max(1, box.width - padding * 2)
    max_height = max(1, box.height - padding * 2)
    lines = wrap_text_to_width(text, font, max_width, draw)
    line_height = _line_height(font, draw) + style.line_spacing
    max_lines = max(1, max_height // max(1, line_height))

    y = box.y + padding
    for line in lines[:max_lines]:
        line_width = _text_width(line, font, draw)
        if style.align == "center":
            x = box.x + padding + max(0, (max_width - line_width) // 2)
        elif style.align == "right":
            x = box.x + padding + max(0, max_width - line_width)
        else:
            x = box.x + padding

        draw.text((x, y), line, font=font, fill=style.fill)
        y += line_height


def _text_width(text: str, font: ImageFont.FreeTypeFont, draw: ImageDraw.ImageDraw) -> int:
    bbox = draw.textbbox((0, 0), text, font=font)
    return bbox[2] - bbox[0]


def _line_height(font: ImageFont.FreeTypeFont, draw: ImageDraw.ImageDraw) -> int:
    bbox = draw.textbbox((0, 0), "가Ay", font=font)
    return bbox[3] - bbox[1]

