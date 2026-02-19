"""SVG and text overlay pre-rendering."""
from __future__ import annotations

from typing import Optional, Union

from PIL import Image, ImageDraw, ImageFont

from .config import OverlayConfig, VideoConfig, resolve_font_path, resolve_position


def _prerender_svg(
    ov: OverlayConfig, canvas_w: int, canvas_h: int
) -> tuple[Image.Image, int, int]:
    """Render an SVG overlay to a positioned RGBA image."""
    try:
        import cairosvg
    except ImportError:
        raise ImportError(
            "cairosvg is required for SVG overlays. "
            "Install it with: pip install cairosvg\n"
            "Also ensure system libraries: apt install libcairo2-dev"
        )

    with open(ov.file, "rb") as f:
        svg_data = f.read()

    output_width = ov.width or canvas_w // 4
    png_bytes = cairosvg.svg2png(bytestring=svg_data, output_width=output_width)

    import io
    img = Image.open(io.BytesIO(png_bytes)).convert("RGBA")

    # Apply opacity
    if ov.opacity < 1.0:
        r, g, b, a = img.split()
        a = a.point(lambda v: int(v * ov.opacity))
        img = Image.merge("RGBA", (r, g, b, a))

    x, y = resolve_position(ov.position, img.width, img.height, canvas_w, canvas_h)
    return img, x, y


def _prerender_text(
    ov: OverlayConfig, canvas_w: int, canvas_h: int
) -> tuple[Image.Image, int, int]:
    """Render a text overlay to a minimum-size RGBA image."""
    font_path = resolve_font_path(ov.font)
    font = ImageFont.truetype(font_path, ov.font_size)

    # Parse color
    color_hex = ov.color.lstrip("#")
    if len(color_hex) == 3:
        color_hex = "".join(c * 2 for c in color_hex)
    try:
        r = int(color_hex[0:2], 16)
        g = int(color_hex[2:4], 16)
        b = int(color_hex[4:6], 16)
    except (ValueError, IndexError):
        r, g, b = 255, 255, 255

    alpha = int(ov.opacity * 255)

    # Measure text
    dummy = Image.new("RGBA", (1, 1))
    draw = ImageDraw.Draw(dummy)
    bbox = draw.textbbox((0, 0), ov.content, font=font)
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]

    # Create surface just big enough
    img = Image.new("RGBA", (text_w, text_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    # Offset by bbox origin so text renders at (0,0)
    draw.text((-bbox[0], -bbox[1]), ov.content, fill=(r, g, b, alpha), font=font)

    x, y = resolve_position(ov.position, text_w, text_h, canvas_w, canvas_h)
    return img, x, y


def prerender_overlay(
    ov: OverlayConfig, canvas_w: int, canvas_h: int
) -> tuple[Image.Image, int, int]:
    """Pre-render an overlay and return (rgba_image, x, y)."""
    if ov.type == "svg":
        return _prerender_svg(ov, canvas_w, canvas_h)
    elif ov.type == "text":
        return _prerender_text(ov, canvas_w, canvas_h)
    else:
        raise ValueError(f"Unknown overlay type: {ov.type!r}. Expected 'svg' or 'text'.")
