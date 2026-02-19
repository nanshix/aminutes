"""Config dataclasses, YAML loading, validation, and helpers."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Optional, Union

import yaml


# ---------------------------------------------------------------------------
# Dataclasses
# ---------------------------------------------------------------------------

@dataclass
class OutputConfig:
    width: int = 1920
    height: int = 1080
    fps: int = 30
    file: str = "output.mp4"
    codec: str = "libx264"
    crf: int = 23


@dataclass
class BackgroundConfig:
    image: Optional[str] = None
    blur: int = 0
    darken: float = 0.0  # 0.0–1.0


@dataclass
class BoxConfig:
    enabled: bool = False
    color: str = "#1e1e2e"
    padding: int = 20
    radius: int = 12


@dataclass
class CodeConfig:
    file: str = ""
    language: str = "python"
    theme: str = "monokai"
    font: Optional[str] = None
    font_size: int = 20
    position: Union[str, list] = "center"
    chars_per_second: float = 30.0
    show_cursor: bool = True
    box: bool = True
    box_color: str = "#1e1e2e"
    box_padding: int = 20
    box_radius: int = 12


@dataclass
class AudioConfig:
    file: Optional[str] = None
    volume: float = 1.0
    loop: bool = True
    fade_in: float = 1.0
    fade_out: float = 2.0


@dataclass
class OverlayConfig:
    type: str = "text"
    # SVG fields
    file: Optional[str] = None
    width: Optional[int] = None
    # Text fields
    content: Optional[str] = None
    font: Optional[str] = None
    font_size: int = 32
    color: str = "#ffffff"
    # Common
    position: Union[str, list] = "top-left"
    opacity: float = 1.0


@dataclass
class TimingConfig:
    intro_hold: float = 1.0
    outro_hold: float = 2.0


@dataclass
class VideoConfig:
    output: OutputConfig = field(default_factory=OutputConfig)
    background: BackgroundConfig = field(default_factory=BackgroundConfig)
    code: CodeConfig = field(default_factory=CodeConfig)
    audio: AudioConfig = field(default_factory=AudioConfig)
    overlays: list[OverlayConfig] = field(default_factory=list)
    timing: TimingConfig = field(default_factory=TimingConfig)


# ---------------------------------------------------------------------------
# YAML loading
# ---------------------------------------------------------------------------

def _dict_to_output(d: dict) -> OutputConfig:
    cfg = OutputConfig()
    cfg.width = d.get("width", cfg.width)
    cfg.height = d.get("height", cfg.height)
    cfg.fps = d.get("fps", cfg.fps)
    cfg.file = d.get("file", cfg.file)
    cfg.codec = d.get("codec", cfg.codec)
    cfg.crf = d.get("crf", cfg.crf)
    return cfg


def _dict_to_background(d: dict) -> BackgroundConfig:
    cfg = BackgroundConfig()
    cfg.image = d.get("image", cfg.image)
    cfg.blur = d.get("blur", cfg.blur)
    cfg.darken = d.get("darken", cfg.darken)
    return cfg


def _dict_to_code(d: dict) -> CodeConfig:
    cfg = CodeConfig()
    cfg.file = d.get("file", cfg.file)
    cfg.language = d.get("language", cfg.language)
    cfg.theme = d.get("theme", cfg.theme)
    cfg.font = d.get("font", cfg.font)
    cfg.font_size = d.get("font_size", cfg.font_size)
    cfg.position = d.get("position", cfg.position)
    cfg.chars_per_second = float(d.get("chars_per_second", cfg.chars_per_second))
    cfg.show_cursor = d.get("show_cursor", cfg.show_cursor)
    cfg.box = d.get("box", cfg.box)
    cfg.box_color = d.get("box_color", cfg.box_color)
    cfg.box_padding = d.get("box_padding", cfg.box_padding)
    cfg.box_radius = d.get("box_radius", cfg.box_radius)
    return cfg


def _dict_to_audio(d: dict) -> AudioConfig:
    cfg = AudioConfig()
    cfg.file = d.get("file", cfg.file)
    cfg.volume = float(d.get("volume", cfg.volume))
    cfg.loop = d.get("loop", cfg.loop)
    cfg.fade_in = float(d.get("fade_in", cfg.fade_in))
    cfg.fade_out = float(d.get("fade_out", cfg.fade_out))
    return cfg


def _dict_to_overlay(d: dict) -> OverlayConfig:
    cfg = OverlayConfig()
    cfg.type = d.get("type", cfg.type)
    cfg.file = d.get("file", cfg.file)
    cfg.width = d.get("width", cfg.width)
    cfg.content = d.get("content", cfg.content)
    cfg.font = d.get("font", cfg.font)
    cfg.font_size = d.get("font_size", cfg.font_size)
    cfg.color = d.get("color", cfg.color)
    cfg.position = d.get("position", cfg.position)
    cfg.opacity = float(d.get("opacity", cfg.opacity))
    return cfg


def _dict_to_timing(d: dict) -> TimingConfig:
    cfg = TimingConfig()
    cfg.intro_hold = float(d.get("intro_hold", cfg.intro_hold))
    cfg.outro_hold = float(d.get("outro_hold", cfg.outro_hold))
    return cfg


def load_config(path: str) -> VideoConfig:
    """Load and parse a YAML config file into a VideoConfig."""
    with open(path) as f:
        raw = yaml.safe_load(f)

    if raw is None:
        raw = {}

    cfg = VideoConfig()
    if "output" in raw:
        cfg.output = _dict_to_output(raw["output"])
    if "background" in raw:
        cfg.background = _dict_to_background(raw["background"])
    if "code" in raw:
        cfg.code = _dict_to_code(raw["code"])
    if "audio" in raw:
        cfg.audio = _dict_to_audio(raw["audio"])
    if "overlays" in raw and raw["overlays"]:
        cfg.overlays = [_dict_to_overlay(o) for o in raw["overlays"]]
    if "timing" in raw:
        cfg.timing = _dict_to_timing(raw["timing"])

    return cfg


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def validate_config(cfg: VideoConfig) -> list[str]:
    """Return list of error strings; empty means valid."""
    errors = []

    # Output dimensions must be even for H.264
    if cfg.output.width % 2 != 0:
        errors.append(f"output.width ({cfg.output.width}) must be even for H.264")
    if cfg.output.height % 2 != 0:
        errors.append(f"output.height ({cfg.output.height}) must be even for H.264")

    # Code file must exist
    if cfg.code.file:
        if not os.path.isfile(cfg.code.file):
            errors.append(f"code.file not found: {cfg.code.file}")
    else:
        errors.append("code.file is required")

    # Background image if specified
    if cfg.background.image and not os.path.isfile(cfg.background.image):
        errors.append(f"background.image not found: {cfg.background.image}")

    # Audio file if specified
    if cfg.audio.file and not os.path.isfile(cfg.audio.file):
        errors.append(f"audio.file not found: {cfg.audio.file}")

    # Clamp audio fade
    if cfg.audio.fade_out > cfg.timing.outro_hold:
        errors.append(
            f"audio.fade_out ({cfg.audio.fade_out}s) > timing.outro_hold "
            f"({cfg.timing.outro_hold}s); fade will be clamped"
        )

    # Overlay files
    for i, ov in enumerate(cfg.overlays):
        if ov.type == "svg":
            if not ov.file:
                errors.append(f"overlays[{i}]: svg overlay requires 'file'")
            elif not os.path.isfile(ov.file):
                errors.append(f"overlays[{i}]: svg file not found: {ov.file}")
        elif ov.type == "text":
            if not ov.content:
                errors.append(f"overlays[{i}]: text overlay requires 'content'")

    return errors


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

SYSTEM_FONT_FALLBACK = "/usr/share/fonts/truetype/ubuntu/UbuntuMono-R.ttf"
JETBRAINS_FONT = os.path.join(os.path.dirname(os.path.dirname(__file__)), "fonts", "JetBrainsMono-Regular.ttf")


def resolve_font_path(font: Optional[str]) -> str:
    """Resolve font path: explicit > JetBrains bundled > system fallback."""
    if font and os.path.isfile(font):
        return font
    if os.path.isfile(JETBRAINS_FONT):
        return JETBRAINS_FONT
    if os.path.isfile(SYSTEM_FONT_FALLBACK):
        return SYSTEM_FONT_FALLBACK
    raise FileNotFoundError(
        f"No font found. Tried: {font!r}, {JETBRAINS_FONT!r}, {SYSTEM_FONT_FALLBACK!r}\n"
        "Download JetBrains Mono or provide a font path."
    )


def resolve_position(
    position: Union[str, list],
    element_w: int,
    element_h: int,
    canvas_w: int,
    canvas_h: int,
    padding: int = 30,
) -> tuple[int, int]:
    """Convert a position spec to (x, y) pixel coordinates."""
    if isinstance(position, (list, tuple)):
        return int(position[0]), int(position[1])

    pos = position.lower().strip()
    cx = (canvas_w - element_w) // 2
    cy = (canvas_h - element_h) // 2

    mapping = {
        "center":        (cx, cy),
        "top-left":      (padding, padding),
        "top-right":     (canvas_w - element_w - padding, padding),
        "bottom-left":   (padding, canvas_h - element_h - padding),
        "bottom-right":  (canvas_w - element_w - padding, canvas_h - element_h - padding),
        "top-center":    (cx, padding),
        "bottom-center": (cx, canvas_h - element_h - padding),
    }
    if pos not in mapping:
        raise ValueError(
            f"Unknown position {position!r}. "
            f"Valid: {', '.join(mapping.keys())} or [x, y]"
        )
    return mapping[pos]


def compute_duration(cfg: VideoConfig, total_chars: int) -> float:
    """Total video duration in seconds."""
    typing_time = total_chars / cfg.code.chars_per_second
    return cfg.timing.intro_hold + typing_time + cfg.timing.outro_hold
