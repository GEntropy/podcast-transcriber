#!/usr/bin/env python3
"""
Podcast transcription pipeline (shareable edition).
Apple Podcasts URL or local audio -> download -> transcribe -> Obsidian-friendly markdown.

Output directory is read from ~/.config/podcast-transcriber/config.json.
The companion SKILL.md handles first-run setup via the agent.
You can also override per-call with --output-dir or --output.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent
SKILL_DIR = SCRIPT_DIR.parent
TMP_DIR = SKILL_DIR / "tmp"

CONFIG_DIR = Path.home() / ".config" / "podcast-transcriber"
CONFIG_PATH = CONFIG_DIR / "config.json"

MODEL = "mlx-community/whisper-large-v3-turbo"


def load_config() -> dict:
    if CONFIG_PATH.exists():
        try:
            return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}
    return {}


def save_config(cfg: dict) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def resolve_output_dir(args) -> Path:
    """Decide output directory. Priority: --output (its parent) > --output-dir > config > raise."""
    if args.output:
        return Path(args.output).expanduser().resolve().parent
    if args.output_dir:
        return Path(args.output_dir).expanduser().resolve()
    cfg = load_config()
    if cfg.get("output_dir"):
        return Path(cfg["output_dir"]).expanduser().resolve()
    raise SystemExit(
        "[error] No output directory configured.\n"
        f"        Create {CONFIG_PATH} with:\n"
        '          {\"output_dir\": \"/absolute/path/to/your/notes\"}\n'
        "        Or pass --output-dir <path> for this run.\n"
        "        If you launched this from an agent (Claude/Codex/etc.), the SKILL.md flow\n"
        "        will ask you on first use and write the config for you."
    )


def slugify(text: str, max_len: int = 60) -> str:
    text = re.sub(r"[^\w一-鿿\s-]", "", text)
    text = re.sub(r"[\s_]+", "-", text.strip())
    return text[:max_len].rstrip("-") or "podcast"


def download_audio(url: str, dest_dir: Path) -> Path:
    import requests

    print(f"[download] {url[:80]}...")
    resp = requests.get(url, stream=True, timeout=60)
    resp.raise_for_status()

    content_type = resp.headers.get("content-type", "")
    ext = ".mp3"
    if "mp4" in content_type or "m4a" in content_type:
        ext = ".m4a"

    dest = dest_dir / f"episode{ext}"
    total = int(resp.headers.get("content-length", 0))
    downloaded = 0

    with open(dest, "wb") as f:
        for chunk in resp.iter_content(chunk_size=1024 * 1024):
            f.write(chunk)
            downloaded += len(chunk)
            if total > 0:
                pct = downloaded * 100 // total
                print(
                    f"\r[download] {pct}% ({downloaded // (1024*1024)}MB / {total // (1024*1024)}MB)",
                    end="",
                    flush=True,
                )
    print()
    return dest


def convert_to_wav(audio_path: Path, dest_dir: Path) -> Path:
    """Convert any audio to 16kHz mono WAV for Whisper."""
    wav_path = dest_dir / "episode_16k.wav"
    print("[ffmpeg] Converting to 16kHz mono WAV...")
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(audio_path), "-ar", "16000", "-ac", "1", str(wav_path)],
        capture_output=True,
        check=True,
    )
    return wav_path


def transcribe(wav_path: Path, language: str = "zh") -> dict:
    import mlx_whisper

    print(f"[transcribe] model={MODEL} lang={language}")
    print("[transcribe] ~15-20 min for a 90-min episode on Apple Silicon...")
    start = time.time()
    result = mlx_whisper.transcribe(
        str(wav_path),
        path_or_hf_repo=MODEL,
        language=language,
        verbose=True,
    )
    print(f"[transcribe] Done in {time.time() - start:.0f}s")
    return result


def format_timestamp(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def format_duration(ms: int | None) -> str:
    if not ms:
        return ""
    total_s = ms // 1000
    h = total_s // 3600
    m = (total_s % 3600) // 60
    s = total_s % 60
    if h > 0:
        return f"{h}小时{m}分{s}秒"
    return f"{m}分{s}秒"


def build_markdown(metadata: dict, segments: list[dict], language: str) -> str:
    today = time.strftime("%Y-%m-%d")
    title = metadata.get("title", "Unknown Episode")
    show = metadata.get("show_name", "")
    published = metadata.get("published", "")
    url = metadata.get("url", "")
    duration = format_duration(metadata.get("duration_ms"))

    lines = [
        "---",
        "type: source",
        f'url: "{url}"',
        f'title: "{title}"',
        f'author: "{show}"',
        f"published: {published}",
        f"date_fetched: {today}",
        f"keywords: [podcast, {language}]",
        f'duration: "{duration}"',
        "---",
        "",
        f"# {title}",
        "",
    ]
    if duration:
        lines.append(f"**节目**: {show} | **时长**: {duration}")
    elif show:
        lines.append(f"**节目**: {show}")
    if url:
        lines.append(f"**原始链接**: [Apple Podcasts]({url})")
    lines.extend(["", "---", "", "## 转录全文", ""])

    last_ts_minute = -5.0
    for seg in segments:
        start = seg.get("start", 0)
        text = seg.get("text", "").strip()
        if not text:
            continue
        current_minute = start / 60
        if current_minute - last_ts_minute >= 5:
            lines.append(f"\n**[{format_timestamp(start)}]**\n")
            last_ts_minute = current_minute
        lines.append(text)

    return "\n".join(lines)


def cmd_set_output_dir(path_str: str) -> None:
    path = Path(path_str).expanduser().resolve()
    path.mkdir(parents=True, exist_ok=True)
    cfg = load_config()
    cfg["output_dir"] = str(path)
    save_config(cfg)
    print(f"[config] output_dir = {path}")
    print(f"[config] saved to {CONFIG_PATH}")


def cmd_show_config() -> None:
    cfg = load_config()
    if not cfg:
        print(f"[config] (empty) — {CONFIG_PATH} does not exist or is empty")
        return
    print(f"[config] {CONFIG_PATH}")
    print(json.dumps(cfg, ensure_ascii=False, indent=2))


def cmd_transcribe(args: argparse.Namespace) -> None:
    output_dir = resolve_output_dir(args)
    output_dir.mkdir(parents=True, exist_ok=True)

    TMP_DIR.mkdir(parents=True, exist_ok=True)
    work_dir = Path(tempfile.mkdtemp(dir=TMP_DIR))

    try:
        input_path = Path(args.input)
        is_local = input_path.exists() and input_path.is_file()

        if is_local:
            metadata = {
                "title": input_path.stem,
                "show_name": "",
                "published": "",
                "url": "",
                "duration_ms": None,
            }
            audio_path = input_path
        else:
            if args.audio_url:
                metadata = {
                    "title": "Unknown",
                    "show_name": "",
                    "published": "",
                    "url": args.input,
                    "duration_ms": None,
                }
                audio_url = args.audio_url
            else:
                sys.path.insert(0, str(SCRIPT_DIR))
                from resolve_url import resolve

                print(f"[resolve] {args.input}")
                metadata = resolve(args.input)
                metadata["url"] = args.input
                audio_url = metadata["audio_url"]
                print(f"[resolve] {metadata['title']} ({metadata['show_name']})")

            audio_path = download_audio(audio_url, work_dir)

        if is_local and audio_path.suffix.lower() == ".wav":
            wav_path = audio_path
        else:
            wav_path = convert_to_wav(audio_path, work_dir)
            if not is_local:
                audio_path.unlink(missing_ok=True)

        result = transcribe(wav_path, language=args.language)
        segments = result.get("segments", [])
        md_content = build_markdown(metadata, segments, args.language)

        if args.output:
            output_path = Path(args.output).expanduser().resolve()
        else:
            today = time.strftime("%Y-%m-%d")
            slug = slugify(metadata.get("title", "podcast"))
            output_path = output_dir / f"{today}-{slug}.md"

        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(md_content, encoding="utf-8")

        print(f"\n[done] Transcript: {output_path}")
        print(f"[done] Segments: {len(segments)}")

    finally:
        import shutil

        if work_dir.exists():
            shutil.rmtree(work_dir, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser(
        description="Transcribe podcasts to Obsidian-friendly Markdown.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  # First-time setup (or run via the SKILL.md agent flow):\n"
            "  transcribe.py --set-output-dir ~/Documents/Podcasts\n"
            "\n"
            "  # Show current config:\n"
            "  transcribe.py --show-config\n"
            "\n"
            "  # Transcribe an Apple Podcasts episode (Chinese, default):\n"
            "  transcribe.py 'https://podcasts.apple.com/.../id123?i=456'\n"
            "\n"
            "  # English podcast:\n"
            "  transcribe.py 'https://podcasts.apple.com/...' --language en\n"
            "\n"
            "  # Local audio file, output to a specific directory just this once:\n"
            "  transcribe.py ./episode.mp3 --output-dir ~/Notes/Inbox\n"
        ),
    )
    parser.add_argument("input", nargs="?", help="Apple Podcasts URL or local audio file path")
    parser.add_argument("--audio-url", help="Direct audio URL (skip Apple Podcasts resolution)")
    parser.add_argument("--language", default="zh", help="Language code (default: zh)")
    parser.add_argument("--output", help="Exact output file path (overrides output_dir for this run)")
    parser.add_argument("--output-dir", help="Output directory for this run (overrides config)")
    parser.add_argument("--set-output-dir", help="Save default output directory to config and exit")
    parser.add_argument("--show-config", action="store_true", help="Print current config and exit")
    args = parser.parse_args()

    if args.show_config:
        cmd_show_config()
        return
    if args.set_output_dir:
        cmd_set_output_dir(args.set_output_dir)
        return
    if not args.input:
        parser.error("input is required (Apple Podcasts URL or local audio file)")

    cmd_transcribe(args)


if __name__ == "__main__":
    main()
