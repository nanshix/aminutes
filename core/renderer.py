"""Frame compositor — ties together background, overlays, and typewriter."""
from __future__ import annotations

import subprocess
from typing import Optional

from PIL import Image, ImageFilter
from tqdm import tqdm

from .config import VideoConfig, compute_duration
from .encoder import (
    build_ffmpeg_cmd,
    finish_encoding,
    open_ffmpeg,
    write_frame,
)
from .overlays import prerender_overlay
from .typewriter import TypewriterRenderer, chars_for_frame


class VideoRenderer:
    """Orchestrates the full render pipeline."""

    def __init__(self, cfg: VideoConfig):
        self.cfg = cfg
        self.W = cfg.output.width
        self.H = cfg.output.height

        # Load and prepare background
        self.bg = self._prepare_background()

        # Pre-render overlays: list of (img, x, y)
        self.overlays: list[tuple[Image.Image, int, int]] = []
        for ov in cfg.overlays:
            self.overlays.append(prerender_overlay(ov, self.W, self.H))

        # Load code
        with open(cfg.code.file) as f:
            code_text = f.read()
        self.code_text = code_text

        # Init typewriter renderer
        self.typewriter = TypewriterRenderer(cfg, code_text)
        self.total_chars = self.typewriter.total_chars

        # Compute duration and frame count
        self.total_duration = compute_duration(cfg, self.total_chars)
        self.total_frames = int(self.total_duration * cfg.output.fps)

    def _prepare_background(self) -> Image.Image:
        """Load, blur, and darken the background image."""
        cfg = self.cfg
        if cfg.background.image:
            bg = Image.open(cfg.background.image).convert("RGB")
            bg = bg.resize((self.W, self.H), Image.LANCZOS)
        else:
            bg = Image.new("RGB", (self.W, self.H), (0, 0, 0))

        if cfg.background.blur > 0:
            bg = bg.filter(ImageFilter.GaussianBlur(cfg.background.blur))

        if cfg.background.darken > 0.0:
            # Blend toward black
            black = Image.new("RGB", (self.W, self.H), (0, 0, 0))
            bg = Image.blend(bg, black, cfg.background.darken)

        return bg

    def render_frame(self, frame_idx: int) -> bytes:
        """Composite one frame and return raw RGB24 bytes."""
        cfg = self.cfg

        # 1. Fresh background copy
        frame = self.bg.copy().convert("RGBA")

        # 2. Composite static overlays
        for ov_img, x, y in self.overlays:
            alpha = ov_img.split()[3] if ov_img.mode == "RGBA" else None
            frame.paste(ov_img, (x, y), mask=alpha)

        # 3. Composite code surface
        shown = chars_for_frame(
            frame_idx,
            cfg.output.fps,
            cfg.timing.intro_hold,
            cfg.code.chars_per_second,
            self.total_chars,
        )
        code_surface = self.typewriter.render_frame(shown)
        frame = Image.alpha_composite(frame, code_surface)

        # 4. Convert to RGB bytes
        return frame.convert("RGB").tobytes()

    def run(self, output_file: str, max_frames: Optional[int] = None) -> None:
        """Run the full render pipeline."""
        cfg = self.cfg
        frames = self.total_frames
        if max_frames is not None:
            frames = min(frames, max_frames)

        cmd = build_ffmpeg_cmd(
            width=self.W,
            height=self.H,
            fps=cfg.output.fps,
            output_file=output_file,
            codec=cfg.output.codec,
            crf=cfg.output.crf,
            audio_file=cfg.audio.file,
            audio_volume=cfg.audio.volume,
            audio_loop=cfg.audio.loop,
            audio_fade_in=cfg.audio.fade_in,
            audio_fade_out=cfg.audio.fade_out,
            total_duration=self.total_duration,
        )

        proc = open_ffmpeg(cmd)

        try:
            with tqdm(total=frames, unit="frame", desc="Rendering") as pbar:
                for i in range(frames):
                    raw = self.render_frame(i)
                    write_frame(proc, raw)
                    pbar.update(1)
        except Exception:
            proc.stdin.close()
            proc.wait()
            raise

        finish_encoding(proc)
