import json
import os
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from PIL import Image

from dr_news import (
    content_key,
    generate_illustration,
    load_sources,
    validate_script,
    youtube_video_id,
)


class YoutubeVideoIdTests(unittest.TestCase):
    def test_extracts_common_video_url_forms(self):
        self.assertEqual(youtube_video_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ"), "dQw4w9WgXcQ")
        self.assertEqual(youtube_video_id("https://youtu.be/dQw4w9WgXcQ?t=4"), "dQw4w9WgXcQ")
        self.assertEqual(youtube_video_id("https://www.youtube.com/shorts/dQw4w9WgXcQ"), "dQw4w9WgXcQ")

    def test_rejects_non_youtube_urls_and_invalid_ids(self):
        for value in ("https://example.com/watch?v=dQw4w9WgXcQ", "bad id"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                youtube_video_id(value)

    def test_loads_and_deduplicates_configured_video_links(self):
        with TemporaryDirectory() as directory:
            config_path = Path(directory) / "sources.json"
            config_path.write_text(
                json.dumps(
                    {
                        "channels": [],
                        "videos": [
                            "https://youtu.be/dQw4w9WgXcQ",
                            "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                        ],
                    }
                ),
                encoding="utf-8",
            )
            sources, warnings = load_sources(config_path)

        self.assertEqual(len(sources), 1)
        self.assertEqual(sources[0].video_id, "dQw4w9WgXcQ")
        self.assertEqual(warnings, [])


class ScriptValidationTests(unittest.TestCase):
    def test_saves_gemini_image_response(self):
        image_bytes = BytesIO()
        Image.new("RGB", (64, 32), "navy").save(image_bytes, format="PNG")
        part = SimpleNamespace(inline_data=SimpleNamespace(data=image_bytes.getvalue()))
        response = SimpleNamespace(
            candidates=[SimpleNamespace(content=SimpleNamespace(parts=[part]))]
        )

        with TemporaryDirectory() as directory, patch.dict(
            os.environ, {"GEMINI_API_KEY": "test-key"}
        ), patch("google.genai.Client") as client_factory:
            client_factory.return_value.models.generate_content.return_value = response
            output = Path(directory) / "illustration.png"
            generate_illustration("Headline", "Story summary", output, "image-model")
            with Image.open(output) as generated:
                self.assertEqual(generated.size, (64, 32))

    def test_rejects_citations_not_in_input_sources(self):
        script = {
            "title": "Daily news",
            "intro": "Welcome",
            "stories": [{"headline": "Story", "narration": "Details", "sources": ["https://example.com"]}],
            "outro": "Goodbye",
        }
        with self.assertRaisesRegex(ValueError, "not an input source"):
            validate_script(script, {"https://www.youtube.com/watch?v=dQw4w9WgXcQ"})

    def test_requires_story_source_citations(self):
        script = {
            "title": "Daily news",
            "intro": "Welcome",
            "stories": [{"headline": "Story", "narration": "Details", "sources": []}],
            "outro": "Goodbye",
        }
        with self.assertRaisesRegex(ValueError, "must cite"):
            validate_script(script, set())

    def test_content_key_is_stable_and_order_independent(self):
        self.assertEqual(content_key("en-US", ["b", "a"]), content_key("en-US", ["a", "b"]))
        self.assertNotEqual(content_key("en-US", ["a"]), content_key("hi-IN", ["a"]))


if __name__ == "__main__":
    unittest.main()
