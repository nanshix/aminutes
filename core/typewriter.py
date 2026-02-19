"""Typewriter code renderer with Pygments syntax highlighting."""
from __future__ import annotations

import warnings
from typing import Optional

from PIL import Image, ImageDraw, ImageFont
from pygments import lex
from pygments.lexers import get_lexer_by_name
from pygments.styles import get_style_by_name
from pygments.token import Token

from .config import VideoConfig, resolve_font_path, resolve_position


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    """Convert '#rrggbb' or '#rgb' to (r, g, b)."""
    h = hex_color.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        return (255, 255, 255)
    try:
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    except ValueError:
        return (255, 255, 255)


def chars_for_frame(
    frame_idx: int,
    fps: int,
    intro_hold: float,
    chars_per_second: float,
    total_chars: int,
) -> int:
    """Return how many characters should be visible at the given frame."""
    t = frame_idx / fps
    typing_time = t - intro_hold
    if typing_time <= 0:
        return 0
    return min(int(typing_time * chars_per_second), total_chars)


class TypewriterRenderer:
    """Pre-processes code and renders per-frame typewriter surfaces."""

    def __init__(self, cfg: VideoConfig, code_text: str):
        self.cfg = cfg
        self.canvas_w = cfg.output.width
        self.canvas_h = cfg.output.height

        # Font
        font_path = resolve_font_path(cfg.code.font)
        self.font = ImageFont.truetype(font_path, cfg.code.font_size)

        # Measure character dimensions
        bbox = self.font.getbbox("M")
        self.char_width = bbox[2] - bbox[0]
        ascent, descent = self.font.getmetrics()
        self.line_height = ascent + descent

        # Tokenize code with Pygments
        lexer = get_lexer_by_name(cfg.code.language, stripall=False)
        style = get_style_by_name(cfg.code.theme)
        style_map = style.style_for_token

        # Build flat chars list: [(char, (r,g,b)), ...]
        self.chars: list[tuple[str, tuple[int, int, int]]] = []
        default_color = _hex_to_rgb(style.background_color or "#ffffff")
        # Use style default foreground
        fg_default_style = style_map(Token)
        if fg_default_style.get("color"):
            default_color = _hex_to_rgb(fg_default_style["color"])
        else:
            default_color = (220, 220, 220)

        for token_type, text in lex(code_text, lexer):
            tok_style = style_map(token_type)
            color_hex = tok_style.get("color")
            if color_hex:
                rgb = _hex_to_rgb(color_hex)
            else:
                rgb = default_color
            for ch in text:
                self.chars.append((ch, rgb))

        self.total_chars = len(self.chars)

        # Measure code area
        lines = code_text.split("\n")
        max_line_len = max((len(l) for l in lines), default=0)
        num_lines = len(lines)

        self.code_w = max_line_len * self.char_width
        self.code_h = num_lines * self.line_height

        # Box dimensions
        pad = cfg.code.box_padding
        self.box_w = self.code_w + 2 * pad
        self.box_h = self.code_h + 2 * pad

        # Warn if overflow
        if self.box_w > self.canvas_w:
            warnings.warn(
                f"Code box width ({self.box_w}px) exceeds canvas width ({self.canvas_w}px)"
            )
        if self.box_h > self.canvas_h:
            warnings.warn(
                f"Code box height ({self.box_h}px) exceeds canvas height ({self.canvas_h}px)"
            )

        # Resolve box position
        box_x, box_y = resolve_position(
            cfg.code.position,
            self.box_w,
            self.box_h,
            self.canvas_w,
            self.canvas_h,
        )
        self.box_x = box_x
        self.box_y = box_y
        self.code_x = box_x + pad
        self.code_y = box_y + pad

        # Box color
        self.box_rgb = _hex_to_rgb(cfg.code.box_color)

    def render_frame(self, chars_shown: int) -> Image.Image:
        """Render a full-canvas RGBA surface for this frame."""
        surface = Image.new("RGBA", (self.canvas_w, self.canvas_h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(surface)

        if self.cfg.code.box and chars_shown > 0:
            r = self.cfg.code.box_radius
            box_xy = [
                self.box_x,
                self.box_y,
                self.box_x + self.box_w,
                self.box_y + self.box_h,
            ]
            draw.rounded_rectangle(box_xy, radius=r, fill=(*self.box_rgb, 220))

        cur_line = 0
        cur_col = 0

        for ch, rgb in self.chars[:chars_shown]:
            if ch == "\n":
                cur_line += 1
                cur_col = 0
                continue
            if ch == "\t":
                # Advance to next 4-column tab stop
                cur_col += 4 - (cur_col % 4)
                continue

            x = self.code_x + cur_col * self.char_width
            y = self.code_y + cur_line * self.line_height
            draw.text((x, y), ch, fill=(*rgb, 255), font=self.font)
            cur_col += 1

        # Draw cursor
        if self.cfg.code.show_cursor and 0 < chars_shown < self.total_chars:
            cx = self.code_x + cur_col * self.char_width
            cy = self.code_y + cur_line * self.line_height
            draw.text((cx, cy), "\u2588", fill=(255, 255, 255, 180), font=self.font)

        return surface
