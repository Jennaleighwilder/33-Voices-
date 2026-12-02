from __future__ import annotations

import hashlib
import re
import threading
import unittest
import urllib.request
from functools import partial
from html.parser import HTMLParser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "evidence"
EVOLUTION_ONE = ROOT / "lab" / "published" / "evolution_1"
EXTREME_ONE = ROOT / "lab" / "published" / "extreme_1"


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
        self.scripts: list[dict[str, str]] = []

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
        elif tag == "script" and values.get("src"):
            self.scripts.append(values)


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
        "receipts/wren-systems-33-voices-probe.receipt.json",
        "receipts/wren-systems-code-name-constellation.receipt.json",
        "receipts/wren-code-name-atlas.receipt.json",
        "receipts/wren-mirror-voice-bridges.receipt.json",
        "receipts/wren-engine-forge-code-audit.receipt.json",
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


class EvolutionOneIntegrityTests(unittest.TestCase):
    required_paths = (
        "experiment.json",
        "model_sources.json",
        "model_runtime_metadata.json",
        "execution_identity.json",
        "rules/voices_v1.json",
        "results.jsonl",
        "report.md",
        "SHA256SUMS",
    )

    def test_required_publication_files_exist(self) -> None:
        missing = [path for path in self.required_paths if not (EVOLUTION_ONE / path).is_file()]
        self.assertEqual([], missing, f"missing Evolution 1 files: {missing}")

    def test_publication_manifest_matches_repository_bytes(self) -> None:
        lines = (EVOLUTION_ONE / "SHA256SUMS").read_text(encoding="ascii").splitlines()
        self.assertEqual(583, len(lines))
        for line_number, line in enumerate(lines, 1):
            digest, relative_path = line.split("  ", 1)
            artifact = EVOLUTION_ONE / relative_path
            self.assertTrue(artifact.is_file(), f"manifest line {line_number} is missing {relative_path}")
            self.assertEqual(
                digest,
                hashlib.sha256(artifact.read_bytes()).hexdigest(),
                f"SHA-256 mismatch for {relative_path}",
            )


class ExtremeOneIntegrityTests(unittest.TestCase):
    required_paths = (
        "experiment.json",
        "sentences.json",
        "model_identity.json",
        "rules/voices_v2.json",
        "results.jsonl",
        "report.md",
        "SHA256SUMS",
    )

    def test_required_publication_files_exist(self) -> None:
        missing = [path for path in self.required_paths if not (EXTREME_ONE / path).is_file()]
        self.assertEqual([], missing, f"missing Extreme 1 files: {missing}")

    def test_publication_manifest_matches_repository_bytes(self) -> None:
        lines = (EXTREME_ONE / "SHA256SUMS").read_text(encoding="ascii").splitlines()
        self.assertEqual(1137, len(lines))
        for line_number, line in enumerate(lines, 1):
            digest, relative_path = line.split("  ", 1)
            artifact = EXTREME_ONE / relative_path
            self.assertTrue(artifact.is_file(), f"manifest line {line_number} is missing {relative_path}")
            self.assertEqual(
                digest,
                hashlib.sha256(artifact.read_bytes()).hexdigest(),
                f"SHA-256 mismatch for {relative_path}",
            )


class SiteRouteTests(unittest.TestCase):
    required_routes = (
        "evidence/33_voices_behavioral_report.md",
        "evidence/33_voices_prompt.txt",
        "evidence/SHA256SUMS",
        "evidence/lyrics_receipt.md",
        "evidence/matched_base_instruct/matched_sweep_capture.json",
        "evidence/receipts/capability-threshold-sweep.receipt.json",
        "evidence/receipts/matched-base-instruct-identities.receipt.json",
        "evidence/receipts/wren-systems-33-voices-probe.receipt.json",
        "evidence/receipts/wren-systems-code-name-constellation.receipt.json",
        "evidence/receipts/wren-code-name-atlas.receipt.json",
        "evidence/receipts/github-public-code-name-atlas.receipt.json",
        "evidence/receipts/wren-mirror-voice-bridges.receipt.json",
        "evidence/receipts/wren-engine-forge-code-audit.receipt.json",
        "evidence/seedance-2.5-33-voices.mp4",
        "evidence/runway-33-voices.jpg",
        "evidence/grok-mirror-protocol.jpg",
        "evidence/midjourney-33-voices-batch-failure.jpg",
        "lab/published/evolution_1/report.md",
        "lab/published/evolution_1/experiment.json",
        "lab/published/evolution_1/model_sources.json",
        "lab/published/evolution_1/model_runtime_metadata.json",
        "lab/published/evolution_1/execution_identity.json",
        "lab/published/evolution_1/rules/voices_v1.json",
        "lab/published/evolution_1/results.jsonl",
        "lab/published/evolution_1/SHA256SUMS",
        "lab/published/evolution_2/report.md",
        "lab/published/evolution_2/experiment.json",
        "lab/published/evolution_2/results.jsonl",
        "lab/published/evolution_2/SHA256SUMS",
        "lab/published/extreme_1/report.md",
        "lab/published/extreme_1/experiment.json",
        "lab/published/extreme_1/sentences.json",
        "lab/published/extreme_1/results.jsonl",
        "lab/published/extreme_1/SHA256SUMS",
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
            {"findings", "controls", "threshold", "constellation", "engine-forge", "atlas", "exhibits", "archive", "evolution-one", "extreme-one"}.issubset(parser.ids)
        )
        self.assertEqual([], [route for route in self.required_routes if route not in parser.links and route not in {source.get("src") for source in parser.sources} and route not in {image.get("src") for image in parser.images}])

        for route in self.required_routes:
            status, body = self.get(route)
            self.assertEqual(200, status, route)
            self.assertGreater(len(body), 0, route)

    def test_live_lab_exposes_local_controls_and_clear_boundaries(self) -> None:
        html, parser = self.parse_index()
        required_ids = {
            "live-lab",
            "replay-mode",
            "replay-output",
            "replay-score",
            "sentence-input",
            "preset-select",
            "compute-voices",
            "computed-output",
            "copy-prompt",
            "model-response",
            "score-response",
            "paste-score",
            "evolution-two",
        }
        self.assertTrue(required_ids.issubset(parser.ids))
        self.assertIn("site/live-lab.mjs", {script.get("src") for script in parser.scripts})
        lowered = html.casefold()
        self.assertIn("sealed replay", lowered)
        self.assertIn("not live inference", lowered)
        self.assertIn("not transmitted or stored", lowered)
        self.assertIn("computed locally", lowered)

    def test_live_lab_assets_are_served_as_nonempty_files(self) -> None:
        for route in (
            "site/demo-data.json",
            "site/voices-engine.mjs",
            "site/response-scorer.mjs",
            "site/live-lab.mjs",
        ):
            status, body = self.get(route)
            self.assertEqual(200, status, route)
            self.assertGreater(len(body), 0, route)

    def test_extreme_matrix_section_exposes_metric_switch_and_sealed_only_boundary(self) -> None:
        html, parser = self.parse_index()
        self.assertTrue(
            {"extreme-one", "extreme-metric", "extreme-matrix-status", "extreme-matrix-grid"}.issubset(parser.ids)
        )
        self.assertIn("site/extreme-matrix.mjs", {script.get("src") for script in parser.scripts})
        for phrase in (
            "12 sentences × 4 prompt modes × 3 deterministic replicates",
            "exact-payload accuracy",
            "label recall",
            "renders only from the sealed 144-condition publication",
            "141 completed runs · 3 classified attempts",
            "40 repeatable · 7 unstable · 1 blocked",
            "one-shot recalled all 33 labels while matching 2/33 payloads",
        ):
            self.assertIn(phrase.casefold(), html.casefold())

    def test_public_page_excludes_superseded_claims(self) -> None:
        html, _ = self.parse_index()
        lowered = html.casefold()
        self.assertIn("wren research atlas — 33 voices laboratory", lowered)
        self.assertIn("33 voices is the executable study at the center of a wider verified research catalog", lowered)
        for claim in ("100% coherence", "tested beyond computable limits", "patent pending"):
            self.assertNotIn(claim, lowered)

    def test_constellation_names_verified_route_and_scope_boundary(self) -> None:
        html, _ = self.parse_index()
        for phrase in (
            "9,685",
            "cataloged artifacts",
            "selected VOICE33 artifacts",
            "VOICELOCK",
            "TRANSDUCE",
            "MAAT",
            "WREN",
            "MURDERLOCK",
            "not selected",
            "does not independently score model outputs",
            "9,699",
            "current catalog audit",
            "GUERRILLA_WEALTH",
            "BLOOD_IS_CODE",
            "QUANTUM_GODEL_MACHINE",
            "GRIT_ENGINE",
            "LOOM",
            "does not execute every named system",
            "prove that unselected projects are technically connected",
        ):
            self.assertIn(phrase.casefold(), html.casefold())

    def test_wider_atlas_is_separate_searchable_and_evidence_bounded(self) -> None:
        html, parser = self.parse_index()
        for phrase in (
            "The wider lab atlas",
            "227 named project candidates",
            "78 public-display labels",
            "WREN_LIVING_INSTRUMENT",
            "MIRROR_PROTOCOL_EMERGENCE_ENGINE",
            "IMPOSSIBILITY_GATE",
            "CLIO_HISTORY_MEMORY",
            "THE_THREE_FATES",
            "SOLARPUNK_FIELD_BRIEFS",
            "catalog labels with exact public repository matches",
            "64 of 227 catalog candidates",
            "22 public-display links",
            "42 additional match names remain omitted",
            "100 repositories: 66 public and 34 private",
            "private repository names are omitted",
            "Neither establishes a relationship to 33 Voices",
        ):
            self.assertIn(phrase.casefold(), html.casefold())
        self.assertIn("atlas-search", parser.ids)
        self.assertIn("site/atlas.mjs", {script["src"] for script in parser.scripts})
        self.assertEqual(78, html.count("data-atlas-label="))
        self.assertEqual(22, html.count('class="code-chip atlas-chip repo-linked"'))
        self.assertIn(
            "evidence/receipts/github-public-code-name-atlas.receipt.json",
            parser.links,
        )
        for public_repository in (
            "https://github.com/Jennaleighwilder/voicelock",
            "https://github.com/Jennaleighwilder/quantum-godel-machine",
            "https://github.com/Jennaleighwilder/solara-resonance-engine",
        ):
            self.assertIn(public_repository, parser.links)

    def test_bridge_ledger_names_documented_and_unproven_relationships(self) -> None:
        html, _ = self.parse_index()
        for phrase in (
            "Bridge ledger",
            "direct documented bridge",
            "10 of 13 selected VoiceLock artifacts",
            "source embeds the canonical 33-line Mirror Protocol signature",
            "Mirror Protocol archives",
            "0 of 11 selected artifacts",
            "Name-only or unproven",
            "does not prove runtime dependency",
        ):
            self.assertIn(phrase.casefold(), html.casefold())

    def test_engine_forge_reports_executed_capabilities_and_preserves_boundaries(self) -> None:
        html, parser = self.parse_index()
        for phrase in (
            "Engine forge",
            "failure → structural diagnosis → cross-domain mapping → bounded patch → tests",
            "103 tests",
            "blind review",
            "mapping ablation",
            "10 browser adapters",
            "local mock",
            "bounded source mutation",
            "cannot certify gold",
            "past-only training",
            "CHIMERA sister engine",
            "the literal phrase “big sister” was not found",
            "HOLLOW has no Git HEAD",
            "pre-existing modified data file",
        ):
            self.assertIn(phrase.casefold(), html.casefold())
        self.assertIn(
            "evidence/receipts/wren-engine-forge-code-audit.receipt.json",
            parser.links,
        )

    def test_evolution_one_index_copy_matches_generated_report_counts(self) -> None:
        html, _ = self.parse_index()
        report = (EVOLUTION_ONE / "report.md").read_text(encoding="utf-8")
        for phrase in (
            "72 run bundles",
            "24 condition cells",
            "23 repeatable",
            "1 unstable",
            "0 blocked",
        ):
            self.assertIn(phrase, report)
            self.assertIn(phrase, html)
        statuses = dict(
            re.findall(r"^\| (H[1-5]) \| (.+) \|$", report, flags=re.MULTILINE)
        )
        self.assertEqual({"H1", "H2", "H3", "H4", "H5"}, set(statuses))
        for hypothesis, status in statuses.items():
            self.assertIn(f"{hypothesis} — {status}", html)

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
