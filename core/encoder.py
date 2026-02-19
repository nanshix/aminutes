"""ffmpeg subprocess management for video encoding."""
from __future__ import annotations

import subprocess
import sys
from typing import Optional


def build_ffmpeg_cmd(
    width: int,
    height: int,
    fps: int,
    output_file: str,
    codec: str,
    crf: int,
    audio_file: Optional[str],
    audio_volume: float,
    audio_loop: bool,
    audio_fade_in: float,
    audio_fade_out: float,
    total_duration: float,
) -> list[str]:
    """Construct the ffmpeg command list."""
    cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo",
        "-pixel_format", "rgb24",
        "-video_size", f"{width}x{height}",
        "-framerate", str(fps),
        "-i", "pipe:0",
    ]

    has_audio = bool(audio_file)

    if has_audio:
        if audio_loop:
            cmd += ["-stream_loop", "-1"]
        cmd += ["-i", audio_file]

        fade_out_start = max(0.0, total_duration - audio_fade_out)
        af_parts = [f"volume={audio_volume}"]
        if audio_fade_in > 0:
            af_parts.append(f"afade=t=in:st=0:d={audio_fade_in}")
        if audio_fade_out > 0:
            af_parts.append(f"afade=t=out:st={fade_out_start:.3f}:d={audio_fade_out}")
        af_filter = ",".join(af_parts)

        cmd += [
            "-af", af_filter,
            "-c:a", "aac",
            "-b:a", "192k",
        ]

    cmd += [
        "-c:v", codec,
        "-pix_fmt", "yuv420p",
        "-crf", str(crf),
        "-preset", "medium",
    ]

    if has_audio:
        cmd += ["-shortest"]

    cmd.append(output_file)
    return cmd


def open_ffmpeg(cmd: list[str]) -> subprocess.Popen:
    """Start ffmpeg process with stdin pipe."""
    return subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=None,
        stderr=None,
    )


def write_frame(proc: subprocess.Popen, frame_bytes: bytes) -> None:
    """Write a single RGB24 frame to ffmpeg stdin."""
    if proc.poll() is not None:
        raise RuntimeError(
            f"ffmpeg process terminated unexpectedly with code {proc.returncode}. "
            "Check ffmpeg output above for details."
        )
    proc.stdin.write(frame_bytes)


def finish_encoding(proc: subprocess.Popen) -> None:
    """Close stdin and wait for ffmpeg to finish."""
    proc.stdin.close()
    returncode = proc.wait()
    if returncode != 0:
        raise RuntimeError(
            f"ffmpeg exited with non-zero code {returncode}. "
            "Check ffmpeg output above for details."
        )
