"""Synthetic audio made with FFmpeg's lavfi sources, so tests need no binary fixtures."""
import shutil
import subprocess
from pathlib import Path


def ffmpeg(*args: str) -> None:
    subprocess.run([shutil.which("ffmpeg"), "-v", "error", "-y", *args], check=True, timeout=60)


def tone(path: Path, seconds=2.0, rate=44100, channels=2, volume=0.3) -> Path:
    layout = "stereo" if channels == 2 else "mono"
    ffmpeg("-f", "lavfi", "-i", f"sine=frequency=440:sample_rate={rate}:duration={seconds}",
           "-af", f"volume={volume},aformat=channel_layouts={layout}", str(path))
    return path


def silence(path: Path, seconds=2.0) -> Path:
    ffmpeg("-f", "lavfi", "-i", f"anullsrc=r=16000:cl=mono", "-t", str(seconds), str(path))
    return path


def video(path: Path, with_audio=True, seconds=1.0) -> Path:
    args = ["-f", "lavfi", "-i", f"color=c=black:s=64x64:d={seconds}"]
    if with_audio:
        args += ["-f", "lavfi", "-i", f"sine=frequency=300:duration={seconds}", "-shortest"]
    ffmpeg(*args, str(path))
    return path
