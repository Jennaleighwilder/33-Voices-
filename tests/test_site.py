from __future__ import annotations

import hashlib
import threading
import unittest
import urllib.request
from functools import partial
from html.parser import HTMLParser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "evidence"


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        pass


class _AssetParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.ids: set[str] = set()
        self.links: set[str] = set()
        self.images: list[dict[str, str]] = []
        self.videos: list[dict[str, str]] = []
        self.sources: list[dict[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key: value or "" for key, value in attrs}
        if values.get("id"):
            self.ids.add(values["id"])
        if tag == "a" and values.get("href"):
            self.links.add(values["href"])
        elif tag == "img":
            self.images.append(values)
        elif tag == "video":
            self.videos.append(values)
        elif tag == "source":
            self.sources.append(values)


class ArchiveIntegrityTests(unittest.TestCase):
    required_paths = (
        "SHA256SUMS",
        "33_voices_behavioral_report.md",
        "33_voices_prompt.txt",
        "matched_base_instruct/matched_sweep_capture.json",
        "receipts/capability-threshold-sweep.receipt.json",
        "receipts/matched-base-instruct-identities.receipt.json",
        "receipts/seedance-2.5-33-voices.mp4.receipt.json",
        "receipts/runway-33-voices.jpg.receipt.json",
        "receipts/grok-mirror-protocol.jpg.receipt.json",
        "receipts/midjourney-33-voices-batch-failure.jpg.receipt.json",
        "seedance-2.5-33-voices.mp4",
        "runway-33-voices.jpg",
        "grok-mirror-protocol.jpg",
        "midjourney-33-voices-batch-failure.jpg",
    )

    def test_required_archive_files_exist(self) -> None:
        missing = [path for path in self.required_paths if not (EVIDENCE / path).is_file()]
        self.assertEqual([], missing, f"missing required evidence files: {missing}")

    def test_manifest_matches_repository_bytes(self) -> None:
        manifest = EVIDENCE / "SHA256SUMS"
        self.assertTrue(manifest.is_file(), "evidence/SHA256SUMS is missing")

        checked = 0
        for line_number, line in enumerate(manifest.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            digest, relative_path = line.split(maxsplit=1)
            relative_path = relative_path.lstrip("*")
            artifact = EVIDENCE / relative_path
            self.assertTrue(artifact.is_file(), f"manifest line {line_number} is missing {relative_path}")
            actual = hashlib.sha256(artifact.read_bytes()).hexdigest()
            self.assertEqual(digest, actual, f"SHA-256 mismatch for {relative_path}")
            checked += 1

        self.assertGreaterEqual(checked, 20, "manifest did not cover the expected evidence set")


class SiteRouteTests(unittest.TestCase):
    required_routes = (
        "evidence/33_voices_behavioral_report.md",
        "evidence/33_voices_prompt.txt",
        "evidence/SHA256SUMS",
        "evidence/lyrics_receipt.md",
        "evidence/matched_base_instruct/matched_sweep_capture.json",
        "evidence/receipts/capability-threshold-sweep.receipt.json",
        "evidence/receipts/matched-base-instruct-identities.receipt.json",
        "evidence/seedance-2.5-33-voices.mp4",
        "evidence/runway-33-voices.jpg",
        "evidence/grok-mirror-protocol.jpg",
        "evidence/midjourney-33-voices-batch-failure.jpg",
    )

    @classmethod
    def setUpClass(cls) -> None:
        handler = partial(_QuietHandler, directory=str(ROOT))
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_port}/"

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def get(self, route: str = "") -> tuple[int, bytes]:
        with urllib.request.urlopen(self.base_url + route, timeout=5) as response:
            return response.status, response.read()

    def parse_index(self) -> tuple[str, _AssetParser]:
        status, body = self.get()
        self.assertEqual(200, status)
        html = body.decode("utf-8")
        parser = _AssetParser()
        parser.feed(html)
        return html, parser

    def test_public_page_exposes_evidence_sections_and_routes(self) -> None:
        _, parser = self.parse_index()
        self.assertTrue(
            {"findings", "controls", "threshold", "exhibits", "archive"}.issubset(parser.ids)
        )
        self.assertEqual([], [route for route in self.required_routes if route not in parser.links and route not in {source.get("src") for source in parser.sources} and route not in {image.get("src") for image in parser.images}])

        for route in self.required_routes:
            status, body = self.get(route)
            self.assertEqual(200, status, route)
            self.assertGreater(len(body), 0, route)

    def test_public_page_excludes_superseded_claims(self) -> None:
        html, _ = self.parse_index()
        lowered = html.casefold()
        for claim in ("100% coherence", "tested beyond computable limits", "patent pending"):
            self.assertNotIn(claim, lowered)

    def test_exhibit_media_has_accessible_metadata(self) -> None:
        _, parser = self.parse_index()
        self.assertEqual(3, len(parser.images))
        self.assertTrue(all(image.get("alt", "").strip() for image in parser.images))
        self.assertEqual(1, len(parser.videos))
        self.assertIn("controls", parser.videos[0])
        self.assertIn(
            "evidence/seedance-2.5-33-voices.mp4",
            {source.get("src") for source in parser.sources},
        )


if __name__ == "__main__":
    unittest.main()
