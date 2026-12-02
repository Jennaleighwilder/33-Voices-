from __future__ import annotations

import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RECEIPT = ROOT / "evidence" / "receipts" / "wren-systems-33-voices-probe.receipt.json"
CONSTELLATION_RECEIPT = ROOT / "evidence" / "receipts" / "wren-systems-code-name-constellation.receipt.json"
ATLAS_RECEIPT = ROOT / "evidence" / "receipts" / "wren-code-name-atlas.receipt.json"
BRIDGES_RECEIPT = ROOT / "evidence" / "receipts" / "wren-mirror-voice-bridges.receipt.json"
GITHUB_ATLAS_RECEIPT = ROOT / "evidence" / "receipts" / "github-public-code-name-atlas.receipt.json"
ENGINE_FORGE_RECEIPT = ROOT / "evidence" / "receipts" / "wren-engine-forge-code-audit.receipt.json"


class WrenProbeReceiptTests(unittest.TestCase):
    def test_receipt_preserves_verified_probe_without_private_command_output(self) -> None:
        payload = json.loads(RECEIPT.read_text(encoding="utf-8"))
        self.assertEqual("33-voices.wren-probe-receipt.v1", payload["schema"])
        self.assertEqual("VERIFIED", payload["status"])
        self.assertEqual(
            "775504642aa0ac205b39a84069d2df577a53f5e7554d52d7da9a45c5f24dedb8",
            payload["source"]["sha256"],
        )
        self.assertEqual(216870, payload["source"]["size"])
        self.assertTrue(payload["probe"]["commands_ok"])
        self.assertTrue(payload["probe"]["library_verified"])
        self.assertEqual(
            {"ALEXANDRIA", "MAAT", "SAINT_JUDE", "WEST_OS"},
            set(payload["probe"]["required_systems"]),
        )
        self.assertTrue(all(payload["probe"]["systems_present"].values()))
        self.assertEqual({0}, set(payload["probe"]["check_exit_codes"].values()))
        self.assertEqual(9685, payload["route"]["catalog_artifacts"])
        self.assertEqual(8, payload["route"]["selected_artifacts"])
        self.assertEqual(["VOICE33"], payload["route"]["project_kinds"])
        self.assertEqual(8, len(payload["route"]["artifacts"]))
        self.assertTrue(all(item["project_kind"] in {"VOICE33", "33_VOICES"} for item in payload["route"]["artifacts"]))
        self.assertTrue(payload["route"]["candidate_scores"][0]["selected"])
        self.assertTrue(all(not item["selected"] for item in payload["route"]["candidate_scores"][1:]))
        self.assertIn("does not independently score model outputs", payload["scope_limit"])

        rendered = RECEIPT.read_text(encoding="utf-8")
        for private_value in ("/Users/", '"stdout"', '"stderr"', '"command"'):
            self.assertNotIn(private_value, rendered)

    def test_current_constellation_receipt_preserves_broad_route_without_overclaiming(self) -> None:
        payload = json.loads(CONSTELLATION_RECEIPT.read_text(encoding="utf-8"))
        self.assertEqual("33-voices.wren-constellation-receipt.v1", payload["schema"])
        self.assertEqual("VERIFIED", payload["status"])
        self.assertEqual(
            "4bf48378a7538c39278a8372f02c7d218eae9e5d14084616503fd3f70e0d2ceb",
            payload["source"]["sha256"],
        )
        self.assertTrue(payload["probe"]["commands_ok"])
        self.assertTrue(payload["probe"]["library_verified"])
        self.assertEqual({0}, set(payload["probe"]["check_exit_codes"].values()))
        self.assertEqual(9699, payload["route"]["catalog_artifacts"])
        self.assertEqual(9, payload["route"]["selected_artifacts"])
        self.assertEqual(9690, payload["route"]["omitted_artifacts"])
        self.assertEqual({"VOICE33", "PUBLIC"}, set(payload["route"]["project_kinds"]))
        self.assertEqual(9, len(payload["route"]["artifacts"]))
        self.assertTrue(payload["route"]["candidate_scores"][0]["selected"])
        unselected = {
            item["project_kind"]
            for item in payload["route"]["candidate_scores"]
            if not item["selected"]
        }
        for project_kind in (
            "GUERRILLA_WEALTH",
            "BLOOD_IS_CODE",
            "QUANTUM_GODEL_MACHINE",
            "GRIT_ENGINE",
            "LOOM",
        ):
            self.assertIn(project_kind, unselected)
        self.assertIn("does not execute every named system", payload["scope_limit"])
        self.assertIn("prove that unselected projects are technically connected", payload["scope_limit"])

        rendered = CONSTELLATION_RECEIPT.read_text(encoding="utf-8")
        for private_value in ("/Users/", '"stdout"', '"stderr"', '"command"', "accountId", "source_path"):
            self.assertNotIn(private_value, rendered)

    def test_atlas_receipt_proves_catalog_scale_and_keeps_editorial_labels_separate(self) -> None:
        payload = json.loads(ATLAS_RECEIPT.read_text(encoding="utf-8"))
        self.assertEqual("wren.public-code-name-atlas.v1", payload["schema"])
        self.assertEqual("VERIFIED", payload["status"])
        self.assertEqual(
            "0dfba2ab942135a642cdc6c7efe25d9a632a23b08e0b07528df18b1c48c994eb",
            payload["source"]["sha256"],
        )
        self.assertEqual(217603, payload["source"]["size"])
        self.assertEqual(9699, payload["catalog"]["artifacts"])
        self.assertEqual(227, payload["catalog"]["candidate_project_kinds"])
        self.assertEqual(["VOICE33"], payload["route"]["selected_project_kinds"])
        families = payload["public_atlas"]["families"]
        labels = [label for family in families for label in family["labels"]]
        self.assertEqual(78, len(labels))
        self.assertEqual(len(labels), len(set(labels)))
        for label in (
            "WREN",
            "MIRROR_PROTOCOL",
            "IMPOSSIBILITY_GATE",
            "CLIO_HISTORY_MEMORY",
            "MOIRAI",
            "SOLARPUNK",
        ):
            self.assertIn(label, labels)
        self.assertIn("editorial public-display selection", payload["public_atlas"]["selection_policy"])
        self.assertIn("does not establish a relationship", payload["scope_limit"])

        rendered = ATLAS_RECEIPT.read_text(encoding="utf-8")
        for private_value in ("/Users/", '"stdout"', '"stderr"', '"command"', "accountId", "source_path"):
            self.assertNotIn(private_value, rendered)

    def test_bridge_receipt_distinguishes_direct_reference_from_name_proximity(self) -> None:
        payload = json.loads(BRIDGES_RECEIPT.read_text(encoding="utf-8"))
        self.assertEqual("wren.mirror-voice-bridge-ledger.v1", payload["schema"])
        self.assertEqual("VERIFIED", payload["status"])
        self.assertEqual(
            "7d4995ce1e751b68cf82eddcdd83dbbe41b2bfd19c07df5bc1547461d0563ff6",
            payload["source"]["sha256"],
        )
        self.assertEqual(726450, payload["source"]["size"])
        self.assertEqual(41, payload["route"]["selected_artifacts"])
        self.assertEqual(
            {"VOICELOCK", "MIRROR_PROTOCOL_EMERGENCE_ENGINE", "LOOM", "MIRROR_PROTOCOL"},
            set(payload["route"]["selected_project_kinds"]),
        )
        ledger = {item["project_kind"]: item for item in payload["bridge_ledger"]}
        self.assertEqual("direct_documented_bridge", ledger["VOICELOCK"]["classification"])
        self.assertEqual(13, ledger["VOICELOCK"]["selected_artifacts"])
        self.assertEqual(10, ledger["VOICELOCK"]["selected_excerpts_with_33_voices"])
        self.assertEqual(12, ledger["VOICELOCK"]["selected_excerpts_with_mirror_protocol"])
        self.assertEqual(10, len(payload["direct_reference_artifacts"]))
        for project_kind in ("MIRROR_PROTOCOL", "MIRROR_PROTOCOL_EMERGENCE_ENGINE", "LOOM"):
            self.assertEqual(0, ledger[project_kind]["selected_excerpts_with_33_voices"])
        self.assertIn("selected search excerpts", payload["scope_limit"])
        self.assertIn("does not prove runtime dependency", payload["scope_limit"])

        rendered = BRIDGES_RECEIPT.read_text(encoding="utf-8")
        for private_value in ("/Users/", '"stdout"', '"stderr"', '"command"', "accountId", "source_path"):
            self.assertNotIn(private_value, rendered)

    def test_github_atlas_receipt_exposes_only_exact_public_repository_matches(self) -> None:
        payload = json.loads(GITHUB_ATLAS_RECEIPT.read_text(encoding="utf-8"))
        self.assertEqual("wren.github-public-code-name-atlas.v1", payload["schema"])
        self.assertEqual("VERIFIED", payload["status"])
        self.assertEqual(100, payload["repository_inventory"]["repository_count"])
        self.assertEqual(66, payload["repository_inventory"]["public_repository_count"])
        self.assertEqual(34, payload["repository_inventory"]["private_repository_count"])
        self.assertTrue(payload["repository_inventory"]["pagination_complete"])
        self.assertEqual(227, payload["matching_method"]["catalog_candidate_labels"])
        self.assertEqual(64, payload["matching_method"]["exact_public_candidate_match_count"])
        self.assertEqual(22, payload["matching_method"]["published_exact_public_match_count"])
        self.assertEqual(42, payload["privacy_boundary"]["withheld_public_match_count"])
        self.assertFalse(payload["privacy_boundary"]["withheld_names_published"])
        matches = payload["published_exact_public_matches"]
        self.assertEqual(22, len(matches))
        self.assertEqual(22, len({item["atlas_label"] for item in matches}))
        self.assertTrue(all(item["visibility"] == "public" for item in matches))
        self.assertTrue(all(item["archived"] is False for item in matches))
        for label in (
            "VOICELOCK",
            "THE_MIRROR_PROTOCOL",
            "QUANTUM_GODEL_MACHINE",
            "SOLARA_RESONANCE_ENGINE",
            "OPIOID_TRACKER",
            "THEFORGOTTENCODE_SITE",
        ):
            self.assertIn(label, {item["atlas_label"] for item in matches})
        self.assertIn("does not establish", payload["scope_limit"])

        rendered = GITHUB_ATLAS_RECEIPT.read_text(encoding="utf-8")
        for private_value in ("/Users/", '"stdout"', '"stderr"', '"command"', "accountId", "source_path"):
            self.assertNotIn(private_value, rendered)

    def test_engine_forge_receipt_binds_runtime_claims_to_code_tests_and_boundaries(self) -> None:
        payload = json.loads(ENGINE_FORGE_RECEIPT.read_text(encoding="utf-8"))
        self.assertEqual("wren.engine-forge-code-audit.v1", payload["schema"])
        self.assertEqual("VERIFIED", payload["status"])
        self.assertEqual("known_unavailable", payload["authority"]["mini_state"])

        audits = payload["audits"]
        self.assertEqual(
            {"transduce", "transduce_cauldron", "hollow_ravens", "hollow_cauldron", "cerebro_chimera"},
            set(audits),
        )
        self.assertEqual(103, audits["transduce"]["unusual_suite"]["tests_run"])
        self.assertEqual(4, audits["transduce"]["unusual_suite"]["tests_skipped"])
        self.assertEqual(0, audits["transduce"]["repository"]["dirty_entries"])
        self.assertEqual("python_3_9_import_incompatibility", audits["transduce"]["preserved_failed_attempt"]["classification"])
        self.assertEqual(10, audits["hollow_ravens"]["configured_adapters"])
        self.assertEqual("local_mock", audits["hollow_ravens"]["dry_run"]["capture_authenticity"])
        self.assertEqual(3, audits["hollow_ravens"]["test_run"]["tests_passed"])
        self.assertFalse(audits["hollow_ravens"]["repository_identity"]["git_head_available"])
        self.assertFalse(audits["hollow_cauldron"]["nonwriting_sample"]["wrote_files"])
        self.assertEqual(5, audits["cerebro_chimera"]["test_run"]["tests_passed"])
        self.assertEqual(1, audits["cerebro_chimera"]["repository"]["preexisting_dirty_entries"])
        self.assertFalse(audits["cerebro_chimera"]["name_boundary"]["literal_big_sister_found"])
        self.assertTrue(audits["cerebro_chimera"]["name_boundary"]["literal_sister_engine_found"])

        rendered = ENGINE_FORGE_RECEIPT.read_text(encoding="utf-8")
        for private_value in ("/Users/", '"stdout"', '"stderr"', '"command"', "accountId", "source_path"):
            self.assertNotIn(private_value, rendered)


if __name__ == "__main__":
    unittest.main()
