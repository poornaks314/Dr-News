#!/usr/bin/env python3
"""Generate a full-length English news bulletin with neural narration."""

from __future__ import annotations

import asyncio
import html
import subprocess
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

import edge_tts
from PIL import Image, ImageDraw, ImageFont


RSS_URL = "https://feeds.bbci.co.uk/news/world/rss.xml"
OUTPUT_DIR = Path("output/full-english")
WIDTH, HEIGHT = 1080, 1920
VOICE = "en-US-AriaNeural"


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    path = (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    )
    return ImageFont.truetype(path, size)


def run(args: list[str]) -> None:
    result = subprocess.run(args, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(f"{args[0]} failed: {result.stderr.strip()}")


def wrapped(draw: ImageDraw.ImageDraw, text: str, face: ImageFont.FreeTypeFont, width: int, limit: int = 7) -> list[str]:
    text = textwrap_safe(text)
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
    return lines[:limit]


def textwrap_safe(text: str) -> str:
    return " ".join(html.unescape(text).replace("\u2018", "'").replace("\u2019", "'").split())


def fetch_items(limit: int = 18) -> list[dict[str, str]]:
    request = urllib.request.Request(RSS_URL, headers={"User-Agent": "Dr-News/1.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        root = ET.fromstring(response.read())

    items: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in root.findall(".//item"):
        title = textwrap_safe(item.findtext("title", default=""))
        summary = textwrap_safe(item.findtext("description", default=""))
        link = item.findtext("link", default="").strip()
        if not title or not summary or not link or title in seen or "/videos/" in link:
            continue
        seen.add(title)
        items.append({"title": title, "summary": summary, "link": link})
        if len(items) == limit:
            break
    if len(items) < limit:
        raise RuntimeError(f"Only found {len(items)} stories; expected at least {limit}.")
    return items


def render_card(index: int, kicker: str, headline: str, summary: str, story_number: int, total: int) -> Path:
    image = Image.new("RGB", (WIDTH, HEIGHT), "#07111f")
    draw = ImageDraw.Draw(image)

    for y in range(HEIGHT):
        ratio = y / HEIGHT
        red = int(7 + 12 * ratio)
        green = int(17 + 24 * ratio)
        blue = int(31 + 34 * ratio)
        draw.line((0, y, WIDTH, y), fill=(red, green, blue))

    draw.rounded_rectangle((70, 86, 1010, 250), radius=34, fill="#111f32")
    draw.text((118, 118), "DR NEWS", font=font(40, True), fill="#55e6bd")
    draw.text((118, 178), kicker.upper(), font=font(27), fill="#b7c5d7")

    draw.rounded_rectangle((70, 310, 1010, 1190), radius=44, fill="#10243a", outline="#31506d", width=5)
    draw.text((118, 355), f"TOP STORY {story_number:02d}", font=font(27, True), fill="#55e6bd")

    title_font = font(56, True)
    title_lines = wrapped(draw, headline, title_font, 820, 5)
    y = 430
    for line in title_lines:
        draw.text((118, y), line, font=title_font, fill="#ffffff")
        y += 69

    summary_font = font(38)
    summary_lines = wrapped(draw, summary, summary_font, 820, 8)
    y = 790
    for line in summary_lines:
        draw.text((118, y), line, font=summary_font, fill="#dce6f2")
        y += 48

    draw.rounded_rectangle((70, 1260, 1010, 1740), radius=38, fill="#132238")
    draw.text((118, 1310), "WHAT WE KNOW", font=font(30, True), fill="#55e6bd")
    detail = (
        "The headline and summary shown here are based on reporting from BBC News. "
        "Independent footage is not used. Read the linked source before relying on any detail."
    )
    y = 1380
    for line in wrapped(draw, detail, font(34), 820, 7):
        draw.text((118, y), line, font=font(34), fill="#ecf3fb")
        y += 44

    draw.text((118, 1810), f"{story_number} OF {total}", font=font(28, True), fill="#55e6bd")
    draw.rounded_rectangle((300, 1818, 1010, 1840), radius=11, fill="#263a50")
    draw.rounded_rectangle(
        (300, 1818, 300 + int(710 * story_number / total), 1840),
        radius=11,
        fill="#55e6bd",
    )
    draw.text((118, 1880), "AI narration  |  Source-linked report", font=font(24), fill="#aebbd0")

    path = OUTPUT_DIR / f"card-{index:02d}.png"
    image.save(path)
    return path


async def synthesize(text: str, path: Path) -> None:
    communicate = edge_tts.Communicate(text, VOICE, rate="+3%", pitch="+2Hz")
    await communicate.save(str(path))


def duration(path: Path) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(result.stdout.strip())


async def main_async() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    items = fetch_items()

    intro = (
        "Good evening and welcome to Dr News. Today we are bringing you the major stories "
        "from around the world. This bulletin is based on a public news feed, and every report "
        "is linked to its original source in the description. Here are today's leading developments."
    )
    outro = (
        "That brings us to the end of this extended bulletin. You have heard a selection of the "
        "latest international and UK headlines, sourced from public reporting. Details can change "
        "after publication, so follow the linked source articles for the latest updates. "
        "Thank you for watching Dr News."
    )

    segments: list[tuple[str, str, str, str]] = [
        ("DAILY WORLD BRIEFING", "The news that matters", "31 December 2026", intro)
    ]
    for item in items:
        narrated = (
            f"{item['title']}. According to the report: {item['summary']} "
            "For the latest verified details and any updates, the original link is listed with this bulletin."
        )
        segments.append((item["title"], item["summary"], item["link"], narrated))
    segments.append(("DAILY WORLD BRIEFING", "End of bulletin", "Sources: BBC News RSS", outro))

    video_segments: list[Path] = []
    audio_segments: list[Path] = []
    total = len(items)
    for index, (headline, summary, source, narration) in enumerate(segments):
        if index == 0:
            card = render_card(index, "DAILY WORLD BRIEFING", "The news that matters", intro, 1, total)
        elif index == len(segments) - 1:
            card = render_card(index, "DAILY WORLD BRIEFING", "Thank you for watching", "Follow the source links for updates.", total, total)
        else:
            card = render_card(index, "WORLD NEWS", headline, summary, index, total)

        voice = OUTPUT_DIR / f"voice-{index:02d}.mp3"
        await synthesize(narration, voice)
        scene_duration = duration(voice)
        video = OUTPUT_DIR / f"scene-{index:02d}.mp4"
        run([
            "ffmpeg", "-y", "-loop", "1", "-framerate", "30", "-i", str(card),
            "-i", str(voice), "-t", f"{scene_duration:.3f}",
            "-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-r", "30", "-shortest", str(video),
        ])
        video_segments.append(video)
        audio_segments.append(voice)

    video_list = OUTPUT_DIR / "video-list.txt"
    video_list.write_text(
        "".join(f"file '{path.resolve().as_posix()}'\n" for path in video_segments),
        encoding="utf-8",
    )
    final = OUTPUT_DIR / "dr-news-full-daily.mp4"
    run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(video_list),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30",
        "-movflags", "+faststart", str(final),
    ])

    print(final.resolve())
    print("Sources:")
    for item in items:
        print(f"- {item['title']}: {item['link']}")
    return 0


def main() -> int:
    return asyncio.run(main_async())


if __name__ == "__main__":
    raise SystemExit(main())
