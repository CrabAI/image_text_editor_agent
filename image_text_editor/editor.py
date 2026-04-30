from __future__ import annotations

from dataclasses import dataclass

from PIL import Image, ImageColor, ImageDraw, ImageFont

from image_text_editor.text_layout import TextBox, TextStyle, draw_text_in_box


@dataclass(frozen=True)
class EditRequest:
    box: TextBox
    text: str
    font: ImageFont.FreeTypeFont
    text_color: str
    background_mode: str
    background_color: str
    align: str
    line_spacing: int


def apply_text_edit(image: Image.Image, request: EditRequest) -> Image.Image:
    """Return a copy of image with the selected area cleared and new text drawn."""
    output = image.convert("RGBA").copy()
    draw = ImageDraw.Draw(output)

    background = _background_fill(output, request.box, request.background_mode, request.background_color)
    draw.rectangle(_box_tuple(request.box), fill=background)

    style = TextStyle(
        fill=ImageColor.getrgb(request.text_color) + (255,),
        align=request.align,
        line_spacing=request.line_spacing,
    )
    draw_text_in_box(draw, request.box, request.text, request.font, style)
    return output


def normalize_box(raw_box: dict, image_width: int, image_height: int) -> TextBox:
    """Convert a canvas rectangle object into clamped image coordinates."""
    x = int(round(raw_box.get("left", 0)))
    y = int(round(raw_box.get("top", 0)))
    width = int(round(raw_box.get("width", 0) * raw_box.get("scaleX", 1)))
    height = int(round(raw_box.get("height", 0) * raw_box.get("scaleY", 1)))

    if width < 0:
        x += width
        width = abs(width)
    if height < 0:
        y += height
        height = abs(height)

    x = max(0, min(x, image_width - 1))
    y = max(0, min(y, image_height - 1))
    width = max(1, min(width, image_width - x))
    height = max(1, min(height, image_height - y))
    return TextBox(x=x, y=y, width=width, height=height)


def _background_fill(
    image: Image.Image,
    box: TextBox,
    background_mode: str,
    background_color: str,
) -> tuple[int, int, int, int]:
    if background_mode == "average":
        return _average_edge_color(image, box)
    return ImageColor.getrgb(background_color) + (255,)


def _average_edge_color(image: Image.Image, box: TextBox) -> tuple[int, int, int, int]:
    """Estimate a plain background color from pixels around the selected box."""
    margin = 3
    left = max(0, box.x - margin)
    top = max(0, box.y - margin)
    right = min(image.width, box.x + box.width + margin)
    bottom = min(image.height, box.y + box.height + margin)

    pixels: list[tuple[int, int, int, int]] = []
    source = image.convert("RGBA")
    for px in range(left, right):
        for py in (top, bottom - 1):
            pixels.append(source.getpixel((px, py)))
    for py in range(top, bottom):
        for px in (left, right - 1):
            pixels.append(source.getpixel((px, py)))

    if not pixels:
        return (255, 255, 255, 255)

    count = len(pixels)
    return tuple(sum(pixel[i] for pixel in pixels) // count for i in range(4))  # type: ignore[return-value]


def _box_tuple(box: TextBox) -> tuple[int, int, int, int]:
    return (box.x, box.y, box.x + box.width, box.y + box.height)

