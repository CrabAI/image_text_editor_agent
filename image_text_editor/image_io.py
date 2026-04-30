from __future__ import annotations

from io import BytesIO

from PIL import Image


def open_uploaded_image(file_obj) -> Image.Image:
    """Open an uploaded image and normalize it to RGBA for predictable editing."""
    image = Image.open(file_obj)
    return image.convert("RGBA")


def image_to_png_bytes(image: Image.Image) -> bytes:
    """Serialize a PIL image to PNG bytes for Streamlit downloads."""
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()

