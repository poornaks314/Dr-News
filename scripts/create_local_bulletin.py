#!/usr/bin/env python3
"""Create a private local English news bulletin from public BBC RSS summaries."""

from __future__ import annotations

import subprocess
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


RSS_URL = "https://feeds.bbci.co.uk/news/world/rss.xml"
OUTPUT_DIR = Path("output/local-english")


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    path = (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    )
    return ImageFont.truetype(path, size)


def wrapped(draw: ImageDraw.ImageDraw, text: str, face: ImageFont.FreeTypeFont, width: int) -> list[str]:
    lines: list[str] = []
    for paragraph in text.split("\n"):
        line = ""
        for word in paragraph.split():
            candidate = f"{line} {word}".strip()
            if draw.textlength(candidate, font=face) <= width:
                line = candidate
            else:
                if line:
                    lines.append(line)
                line = word
        if line:
            lines.append(line)
    return lines


def run(args: list[str]) -> None:
    result = subprocess.run(args, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(f"{args[0]} failed: {result.stderr.strip()}")


def fetch_items() -> list[dict[str, str]]:
    request = urllib.request.Request(RSS_URL, headers={"User-Agent": "Dr-News/1.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        root = ET.fromstring(response.read())

    wanted = (
        "Trump signs legislation",
        "New year ceasefire",
        "Woolworths says cyber-attack",
        "Al Jazeera cameraman",
    )
    items: dict[str, dict[str, str]] = {}
    for item in root.findall(".//item"):
        title = item.findtext("title", default="").strip()
        for prefix in wanted:
            if title.startswith(prefix):
                items[prefix] = {
                    "title": title,
                    "summary": item.findtext("description", default="").strip(),
                    "link": item.findtext("link", default="").strip(),
                }
    return [items[prefix] for prefix in wanted if prefix in items]


def render_card(index: int, headline: str, narration: str, source: str) -> Path:
    width, height = 1080, 1920
    image = Image.new("RGB", (width, height), "#08111f")
    draw = ImageDraw.Draw(image)

    draw.rounded_rectangle((70, 90, 1010, 270), 36, fill="#14243a")
    draw.text((118, 122), "DR NEWS  |  DAILY BULLETIN", font=font(34, True), fill="#55e6bd")
    draw.text((118, 182), "31 DECEMBER 2026", font=font(30), fill="#aebbd0")

    accent = "#55e6bd"
    draw.ellipse((112, 410, 968, 1266), fill="#10243a", outline="#234764", width=5)
    draw.ellipse((190, 488, 890, 1188), fill="#0b192b", outline=accent, width=8)
    draw.text((540, 790), str(index), anchor="mm", font=font(210, True), fill=accent)
    draw.text((540, 1030), "THE BIG STORY", anchor="mm", font=font(30, True), fill="#dfe8f3")

    panel_top = 1320
    draw.rounded_rectangle((70, panel_top, 1010, 1760), 38, fill="#14243a")
    headline_font = font(48, True)
    headline_lines = wrapped(draw, headline, headline_font, 820)[:5]
    y = panel_top + 50
    for line in headline_lines:
        draw.text((130, y), line, font=headline_font, fill="#ffffff")
        y += 62

    draw.text((130, 1650), source, font=font(25), fill="#9eb0c7")
    draw.text((130, 1810), "Locally narrated  |  Sources listed in description", font=font(24), fill="#55e6bd")

    path = OUTPUT_DIR / f"card-{index}.png"
    image.save(path)
    return path


def synthesize(text: str, index: int) -> Path:
    path = OUTPUT_DIR / f"voice-{index}.wav"
    run([
        "espeak-ng",
        "-v", "en-us",
        "-s", "155",
        "-p", "42",
        "-w", str(path),
        text,
    ])
    return path


def duration(path: Path) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
         "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(result.stdout.strip())


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    items = fetch_items()
    if len(items) < 4:
        raise RuntimeError("Could not retrieve all four stories from the BBC RSS feed.")

    intro = (
        "Good evening. Here are four stories worth knowing. "
        "We begin with a major trade and technology move, then follow the latest on Ukraine, "
        "a costly cyber attack, and fighting in Sudan."
    )
    scenes = [
        (intro, "DR NEWS", "December 31, 2026"),
    ]
    for index, item in enumerate(items, start=1):
        narration = f"{item['title']}. {item['summary']}"
        scenes.append((narration, item["title"], item["link"]))
    scenes.append((
        "That is your daily briefing. Facts and links are included for every story. "
        "This is an independent local narration, not footage from the source channels.",
        "Thank you for watching",
        "Sources: BBC News RSS",
    ))

    video_segments: list[Path] = []
    audio_segments: list[Path] = []
    for index, (narration, headline, source) in enumerate(scenes):
        card = render_card(index, headline, narration, source) if index else render_card(index, headline, source, "BBC News RSS")
        voice = synthesize(narration, index)
        scene_duration = duration(voice)
        video = OUTPUT_DIR / f"scene-{index}.mp4"
        run([
            "ffmpeg", "-y", "-loop", "1", "-framerate", "30", "-i", str(card),
            "-t", f"{scene_duration:.3f}", "-c:v", "libx264", "-tune", "stillimage",
            "-pix_fmt", "yuv420p", "-r", "30", str(video),
        ])
        video_segments.append(video)
        audio_segments.append(voice)

    video_list = OUTPUT_DIR / "video-list.txt"
    audio_list = OUTPUT_DIR / "audio-list.txt"
    video_list.write_text("".join(f"file '{path.resolve().as_posix()}'\n" for path in video_segments), encoding="utf-8")
    audio_list.write_text("".join(f"file '{path.resolve().as_posix()}'\n" for path in audio_segments), encoding="utf-8")

    silent = OUTPUT_DIR / "silent.mp4"
    audio = OUTPUT_DIR / "narration.wav"
    final = OUTPUT_DIR / "dr-news-daily.mp4"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(video_list),
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30", str(silent)])
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(audio_list),
         "-c:a", "pcm_s16le", str(audio)])
    run(["ffmpeg", "-y", "-i", str(silent), "-i", str(audio),
         "-c:v", "copy", "-c:a", "aac", "-shortest", "-movflags", "+faststart", str(final)])

    print(final.resolve())
    print("Sources:")
    for item in items:
        print(f"- {item['title']}: {item['link']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
