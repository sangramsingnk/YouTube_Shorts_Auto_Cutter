#!/usr/bin/env python3
"""Turn a local long video into consecutive 57-second vertical clips."""

import argparse
import json
import math
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
CLIP_LENGTH = 57
IMAGE_DURATION = 0.3
FPS = 30
CLIP_FRAMES = CLIP_LENGTH * FPS
RESOLUTIONS = {"4k": (2160, 3840), "1080p": (1080, 1920)}
VIDEO_TYPES = {".mp4", ".mov", ".mkv", ".m4v", ".webm", ".avi"}
IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}


def natural_key(path):
    # img2 precedes img10; case-insensitive, deterministic tie break.
    parts = re.split(r"(\d+)", path.name.casefold())
    return [(0, int(p)) if p.isdigit() else (1, p) for p in parts], path.name


def files_in(folder, extensions):
    if not folder.is_dir():
        raise ValueError(f"Folder not found: {folder}")
    return sorted(
        (p for p in folder.iterdir()
         if p.is_file() and not p.name.startswith(".")
         and p.suffix.lower() in extensions),
        key=natural_key,
    )


def probe(path):
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format",
         "-of", "json", str(path)],
        capture_output=True, text=True, check=True,
    )
    return json.loads(result.stdout)


def first_video(info):
    return next(
        (s for s in info.get("streams", []) if s.get("codec_type") == "video"
         and not s.get("disposition", {}).get("attached_pic", 0)), None
    )


def numeric(value):
    try:
        n = float(value)
        return n if math.isfinite(n) and n > 0 else None
    except (TypeError, ValueError):
        return None


def source_duration(info, video_stream):
    # Prefer the video stream duration; some containers only expose format duration.
    seconds = numeric(video_stream.get("duration"))
    if seconds is None:
        seconds = numeric(info.get("format", {}).get("duration"))
    if seconds is None:
        raise ValueError("Cannot determine source video duration.")
    return seconds


def valid_output(path, width, height, expect_audio):
    if not path.is_file():
        return False
    try:
        info = probe(path)
        v = first_video(info)
        if not v:
            return False
        return (
            v.get("codec_name") == "h264"
            and v.get("width") == width
            and v.get("height") == height
            and v.get("pix_fmt") == "yuv420p"
            and v.get("avg_frame_rate") == f"{FPS}/1"
            and int(v.get("nb_frames", 0)) == CLIP_FRAMES
            and abs(float(v.get("duration", -999)) - CLIP_LENGTH) < 0.01
            and abs(float(info["format"]["duration"]) - CLIP_LENGTH) < 0.05
            and (not expect_audio or any(
                s.get("codec_type") == "audio" and s.get("codec_name") == "aac"
                and abs(float(s.get("duration", -999)) - CLIP_LENGTH) < 0.05
                for s in info.get("streams", [])))
        )
    except (OSError, ValueError, TypeError, KeyError, subprocess.CalledProcessError):
        return False


def make_command(video, video_index, image, target, start, width, height,
                 audio_index, encoder):
    fit = (
        f"scale={width}:{height}:force_original_aspect_ratio=increase:"
        f"force_divisible_by=2,crop={width}:{height},setsar=1"
    )
    # The still replaces the opening 9 video frames, rather than extending
    # the clip or shifting the original audio.
    filters = (
        f"[0:{video_index}]setpts=PTS-STARTPTS,{fit},fps={FPS},format=yuv420p[vid];"
        f"[1:v:0]{fit},format=yuv420p,setpts=PTS-STARTPTS[cover];"
        f"[vid][cover]overlay=0:0:eof_action=repeat:repeatlast=1:"
        f"enable='lt(t,{IMAGE_DURATION})',format=yuv420p[out]"
    )
    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
        "-filter_complex_threads", "2",
        "-ss", str(start), "-i", str(video), "-i", str(image),
        "-filter_complex", filters, "-map", "[out]",
    ]
    if audio_index is not None:
        cmd += ["-map", f"0:{audio_index}", "-af", "apad",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000"]
    else:
        cmd += ["-an"]
    cmd += ["-t", str(CLIP_LENGTH), "-r", str(FPS)]
    if encoder == "hardware":
        cmd += ["-c:v", "h264_videotoolbox",
                "-b:v", "35M" if height == 3840 else "10M"]
    else:
        cmd += ["-c:v", "libx264", "-threads", "4", "-preset", "fast", "-crf", "19"]
    return cmd + ["-pix_fmt", "yuv420p", "-movflags", "+faststart", str(target)]


def options():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--video", type=Path, help="Source video; default: single video in input/")
    p.add_argument("--images", type=Path, default=BASE / "images",
                   help="Opening thumbnail folder (default: images/)")
    p.add_argument("--output", type=Path, default=BASE / "output",
                   help="Output folder (default: output/)")
    p.add_argument("--prefix", help="Output name prefix (default: source filename stem)")
    p.add_argument("--resolution", choices=RESOLUTIONS, default="4k")
    p.add_argument("--encoder", choices=("auto", "hardware", "software"), default="auto")
    p.add_argument("--preview", action="store_true", help="Print plan without encoding")
    p.add_argument("--limit", type=int, help="Create at most this many NEW clips per run")
    return p.parse_args()


def run():
    args = options()
    if args.limit is not None and args.limit < 1:
        raise ValueError("--limit must be a positive number.")
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            raise ValueError(f"{tool} is missing. On Mac, install with: brew install ffmpeg")

    if args.video:
        video = args.video.expanduser().resolve()
        if not video.is_file():
            raise ValueError(f"Video not found: {video}")
    else:
        videos = files_in(BASE / "input", VIDEO_TYPES)
        if len(videos) != 1:
            raise ValueError("Put exactly one video in input/, or specify --video PATH.")
        video = videos[0]

    images = files_in(args.images.expanduser().resolve(), IMAGE_TYPES)
    if not images:
        raise ValueError("No supported images found. Add at least one thumbnail.")
    output_folder = args.output.expanduser().resolve()
    prefix = args.prefix or re.sub(r"[^\w-]+", "_", video.stem).strip("_") or "Short"
    if not re.fullmatch(r"[\w-]+", prefix):
        raise ValueError("Use letters, digits, underscores or hyphens in --prefix.")

    info = probe(video)
    v = first_video(info)
    if v is None:
        raise ValueError("No playable video stream was found.")
    audio = next((s for s in info["streams"] if s.get("codec_type") == "audio"), None)
    audio_index = audio["index"] if audio else None
    audio_expected = audio is not None
    seconds = source_duration(info, v)
    total = int(seconds // CLIP_LENGTH)
    width, height = RESOLUTIONS[args.resolution]
    print(f"Source: {video}\nLength: {seconds:.2f} seconds")
    print(f"Plan: {total} clips × {CLIP_LENGTH}s | {width}×{height} | {FPS} fps")
    print(f"Opening thumbnail: {IMAGE_DURATION}s | {len(images)} image(s), rotating in order")
    print(f"Unused final remainder: {seconds-total*CLIP_LENGTH:.2f}s")
    print(f"Output: {output_folder}")
    if not total:
        raise ValueError("The source is shorter than 57 seconds; no full clips can be created.")

    # Bind an output prefix to its source and image order. This prevents
    # accidentally skipping clips from a different video or resolution.
    manifest = output_folder / f".{prefix}.project.json"
    stat = video.stat()
    settings = {
        "version": 1, "source": video.name,
        "source_bytes": stat.st_size, "source_mtime_ns": stat.st_mtime_ns,
        "images": [p.name for p in images], "resolution": [width, height],
        "duration": CLIP_LENGTH, "opening_image_seconds": IMAGE_DURATION,
        "fps": FPS,
    }
    if manifest.exists():
        if json.loads(manifest.read_text(encoding="utf-8")) != settings:
            raise ValueError(
                "Source, resolution or thumbnail filenames/order changed. "
                "Use a different output folder or prefix for a new project."
            )
    elif any(output_folder.glob(f"{prefix}_*.mp4")):
        raise ValueError("Matching outputs exist without this project's manifest. "
                         "Use a new output folder or prefix to avoid mixing projects.")

    print(f"First thumbnails: {', '.join(p.name for p in images[:5])}")
    if args.preview:
        for i in range(min(total, 10)):
            print(f"  {prefix}_{i+1:03d}.mp4 | start {i*CLIP_LENGTH}s | "
                  f"{images[i % len(images)].name}")
        if total > 10:
            print(f"  ... {total-10} more")
        print("Preview only: nothing created.")
        return

    output_folder.mkdir(parents=True, exist_ok=True)
    if not manifest.exists():
        temp_manifest = manifest.with_suffix(".tmp")
        temp_manifest.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
        temp_manifest.replace(manifest)

    hardware = args.encoder == "hardware" or (
        args.encoder == "auto" and platform.system() == "Darwin")
    created = skipped = 0
    for i in range(total):
        destination = output_folder / f"{prefix}_{i+1:03d}.mp4"
        partial = output_folder / f".{prefix}_{i+1:03d}.partial.mp4"
        if valid_output(destination, width, height, audio_expected):
            print(f"[{i+1}/{total}] Already valid, skipped: {destination.name}", flush=True)
            skipped += 1
            continue
        if args.limit is not None and created >= args.limit:
            break

        image = images[i % len(images)]
        print(f"[{i+1}/{total}] {destination.name} | thumbnail: {image.name}", flush=True)
        choices = ["hardware", "software"] if hardware and args.encoder == "auto" else [
            "hardware" if hardware else "software"]
        try:
            for enc in choices:
                partial.unlink(missing_ok=True)
                result = subprocess.run(
                    make_command(video, v["index"], image, partial, i * CLIP_LENGTH,
                                 width, height, audio_index, enc),
                    capture_output=True, text=True,
                )
                if result.returncode == 0 and valid_output(
                    partial, width, height, audio_expected
                ):
                    partial.replace(destination)
                    created += 1
                    print(f"  Saved (57s / {CLIP_FRAMES} frames): {destination.name}", flush=True)
                    break
                print(f"  {enc} encoding or validation failed.", file=sys.stderr)
                if result.stderr:
                    print(result.stderr.strip(), file=sys.stderr)
                if enc == "hardware" and args.encoder == "auto":
                    hardware = False
                    print("  Falling back to software encoding.", flush=True)
            else:
                raise ValueError(f"Stopped at clip {i+1}; fix the problem and rerun. "
                                 "No unverified output was published.")
        finally:
            partial.unlink(missing_ok=True)

    print(f"Finished this run: {created} new, {skipped} already valid, "
          f"{total - created - skipped} remaining.")
    print("Rerun the same command to continue.")


if __name__ == "__main__":
    try:
        run()
    except KeyboardInterrupt:
        print("\nInterrupted. Rerun to continue.", file=sys.stderr)
        sys.exit(130)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
