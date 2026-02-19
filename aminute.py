#!/usr/bin/env python3
"""aminute — YouTube video generator CLI for ambienceminutes channel."""
from __future__ import annotations

import os
import sys

import click

from core.config import compute_duration, load_config, validate_config
from core.typewriter import chars_for_frame


EXAMPLE_YAML_PATH = os.path.join(os.path.dirname(__file__), "templates", "example.yaml")


def _run_build(config_path: str, output: str, preview: bool) -> None:
    """Shared build logic for build and preview commands."""
    cfg = load_config(config_path)

    # Override output file if provided
    if output:
        cfg.output.file = output

    # Validate
    errors = validate_config(cfg)
    warnings = [e for e in errors if "clamped" in e or ">" in e]
    hard_errors = [e for e in errors if e not in warnings]

    for w in warnings:
        click.echo(f"Warning: {w}", err=True)

    if hard_errors:
        for e in hard_errors:
            click.echo(f"Error: {e}", err=True)
        sys.exit(1)

    # Import here to avoid slow startup on --help
    from core.renderer import VideoRenderer

    renderer = VideoRenderer(cfg)

    if preview:
        # 5 seconds of preview
        max_frames = int(5 * cfg.output.fps)
        base, ext = os.path.splitext(cfg.output.file)
        out_file = base + "_preview" + ext
        click.echo(f"Preview: rendering first 5s → {out_file}")
    else:
        max_frames = None
        out_file = cfg.output.file
        click.echo(f"Building: {out_file} ({renderer.total_frames} frames, {renderer.total_duration:.1f}s)")

    renderer.run(out_file, max_frames=max_frames)
    click.echo(f"Done: {out_file}")


@click.group()
@click.version_option("0.1.0", prog_name="aminute")
def cli():
    """aminute — YouTube video generator for ambienceminutes."""


@cli.command()
@click.argument("config", type=click.Path(exists=True, dir_okay=False))
@click.option("-o", "--output", default="", help="Override output file path.")
def build(config: str, output: str) -> None:
    """Build a full video from CONFIG."""
    _run_build(config, output, preview=False)


@cli.command()
@click.argument("config", type=click.Path(exists=True, dir_okay=False))
def preview(config: str) -> None:
    """Render first 5 seconds of CONFIG as *_preview.mp4."""
    _run_build(config, "", preview=True)


@cli.command()
def new() -> None:
    """Print the example config template to stdout."""
    if not os.path.isfile(EXAMPLE_YAML_PATH):
        click.echo(f"Error: template not found at {EXAMPLE_YAML_PATH}", err=True)
        sys.exit(1)
    with open(EXAMPLE_YAML_PATH) as f:
        click.echo(f.read(), nl=False)


@cli.command()
@click.argument("config", type=click.Path(exists=True, dir_okay=False))
def info(config: str) -> None:
    """Show video info (duration, frames, etc.) without rendering."""
    cfg = load_config(config)

    errors = validate_config(cfg)
    for e in errors:
        click.echo(f"{'Warning' if 'clamped' in e or '>' in e else 'Error'}: {e}", err=True)

    # Load code to count chars
    if cfg.code.file and os.path.isfile(cfg.code.file):
        with open(cfg.code.file) as f:
            code_text = f.read()
        total_chars = len(code_text)
    else:
        total_chars = 0
        click.echo("Warning: code file not found, char count is 0", err=True)

    duration = compute_duration(cfg, total_chars)
    total_frames = int(duration * cfg.output.fps)

    click.echo(f"Output:      {cfg.output.file}")
    click.echo(f"Resolution:  {cfg.output.width}x{cfg.output.height} @ {cfg.output.fps}fps")
    click.echo(f"Codec:       {cfg.output.codec}  CRF={cfg.output.crf}")
    click.echo(f"Duration:    {duration:.2f}s  ({total_frames} frames)")
    click.echo(f"Code file:   {cfg.code.file}  ({total_chars} chars)")
    click.echo(f"Typing:      {cfg.code.chars_per_second} chars/s")
    click.echo(f"Intro hold:  {cfg.timing.intro_hold}s")
    click.echo(f"Outro hold:  {cfg.timing.outro_hold}s")
    click.echo(f"Audio:       {cfg.audio.file or '(none)'}")
    click.echo(f"Overlays:    {len(cfg.overlays)}")
    if cfg.background.image:
        click.echo(f"Background:  {cfg.background.image}")
    else:
        click.echo("Background:  solid black")


if __name__ == "__main__":
    cli()
