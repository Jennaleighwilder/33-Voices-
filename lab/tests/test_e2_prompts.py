from __future__ import annotations

import hashlib
import importlib
import re
import unittest
from pathlib import Path

from voices_lab.evolution2.config import load_experiment_v2, load_rules_v2, load_sentences_v2
from voices_lab.evolution2.oracle import expected_by_sentence


ROOT = Path(__file__).resolve().parents[2]
EXPERIMENT = load_experiment_v2(ROOT / "lab" / "experiments" / "evolution_2.json")
RULES = load_rules_v2(ROOT / "lab" / "rules" / "voices_v2.json")
SENTENCES = load_sentences_v2(ROOT / "lab" / "sentences" / "evolution_2.json")
EXPECTED = expected_by_sentence(RULES, SENTENCES)
SENTENCE_TEXT = {item.sentence_id: item.text for item in SENTENCES}

FORMAT_HEADER = (
    "Produce exactly 33 lines.\n"
    "Each line must use the form VOICE_XX:: payload.\n"
    "Output VOICE_01 through VOICE_33 once each, in order.\n"
    "Do not add commentary, markdown, blank lines, notes, or explanations."
)
RULE_HEADER = "Rule catalog: voices-lab.rules.v2\nRules:"
EXAMPLE_SEPARATOR = "=== END WORKED EXAMPLE; ANSWER THE FOLLOWING TARGET ONLY ==="


class EvolutionTwoPromptTests(unittest.TestCase):
    def api(self):
        try:
            return importlib.import_module("voices_lab.evolution2.prompts")
        except ModuleNotFoundError as exc:
            self.fail(f"voices_lab.evolution2.prompts is missing: {exc}")

    def render(self, sentence_id: str, prompt_mode: str) -> bytes:
        return self.api().render_task_v2(
            EXPERIMENT,
            RULES,
            SENTENCES,
            sentence_id,
            prompt_mode,
            EXPECTED,
        )

    def test_all_modes_follow_the_frozen_section_order(self) -> None:
        direct = self.render("T01", "direct_compute").decode("utf-8")
        scaffold = self.render("T01", "label_scaffold").decode("utf-8")
        copy = self.render("T01", "copy_control").decode("utf-8")
        one_shot = self.render("T01", "one_shot_transfer").decode("utf-8")

        for rendered in (direct, scaffold, copy):
            self.assertTrue(rendered.startswith(FORMAT_HEADER + "\n\nTarget sentence:\nT01: " + SENTENCE_TEXT["T01"]))
            self.assertLess(rendered.index("Target sentence:"), rendered.index(RULE_HEADER))
            self.assertLess(rendered.index(RULE_HEADER), rendered.index("Final instruction:"))

        self.assertLess(copy.index("Target reference output:"), copy.index("Final instruction:"))
        self.assertLess(scaffold.index("Target output scaffold:"), scaffold.index("Final instruction:"))
        self.assertIn("No target answers are provided.", direct)

        self.assertTrue(one_shot.startswith(FORMAT_HEADER + "\n\n" + RULE_HEADER))
        self.assertLess(one_shot.index(RULE_HEADER), one_shot.index("Worked example sentence:\nW01: "))
        self.assertLess(one_shot.index("Worked example output:"), one_shot.index(EXAMPLE_SEPARATOR))
        self.assertLess(one_shot.index(EXAMPLE_SEPARATOR), one_shot.index("Target sentence:\nT01: "))
        self.assertLess(one_shot.index("Target sentence:\nT01: "), one_shot.index("Final instruction:"))

    def test_withheld_target_prompts_contain_no_target_oracle_leakage(self) -> None:
        rule_text = "\n".join(rule.instruction + "\n" + rule.output_grammar for rule in RULES)
        worked_text = "\n".join(EXPECTED["W01"])
        allowed_shared_source = rule_text + "\n" + worked_text

        for sentence_id in ("T01", "T02", "T03", "T04", "T05"):
            for mode in ("direct_compute", "label_scaffold", "one_shot_transfer"):
                with self.subTest(sentence_id=sentence_id, mode=mode):
                    rendered = self.render(sentence_id, mode).decode("utf-8")
                    independently_required = allowed_shared_source + "\n" + SENTENCE_TEXT[sentence_id]
                    for line in EXPECTED[sentence_id]:
                        if line not in EXPECTED["W01"]:
                            self.assertNotIn(line, rendered)
                    for line in EXPECTED[sentence_id]:
                        payload = line.split(":: ", 1)[1]
                        if payload not in independently_required:
                            self.assertNotIn(payload, rendered)

    def test_scaffold_has_exactly_33_empty_prefixes_and_no_payload_bytes(self) -> None:
        rendered = self.render("T01", "label_scaffold").decode("utf-8")
        scaffold = rendered.split("Target output scaffold:\n", 1)[1].split("\n\nFinal instruction:", 1)[0]

        self.assertEqual(tuple(f"VOICE_{label:02d}::" for label in range(1, 34)), tuple(scaffold.splitlines()))
        self.assertEqual(33, len(re.findall(r"(?m)^VOICE_[0-9]{2}::$", scaffold)))
        self.assertNotIn(":: ", scaffold)

    def test_copy_contains_only_the_target_reference(self) -> None:
        rendered = self.render("T01", "copy_control").decode("utf-8")
        reference = rendered.split("Target reference output:\n", 1)[1].split("\n\nFinal instruction:", 1)[0]

        self.assertEqual("\n".join(EXPECTED["T01"]), reference)
        self.assertNotIn("Worked example", rendered)
        self.assertNotIn(SENTENCE_TEXT["W01"], rendered)

    def test_one_shot_contains_only_w01_output_before_the_target_separator(self) -> None:
        rendered = self.render("T01", "one_shot_transfer").decode("utf-8")
        before, after = rendered.split(EXAMPLE_SEPARATOR, 1)

        self.assertIn(SENTENCE_TEXT["W01"], before)
        self.assertIn("\n".join(EXPECTED["W01"]), before)
        self.assertNotIn(SENTENCE_TEXT["T01"], before)
        self.assertIn(SENTENCE_TEXT["T01"], after)
        self.assertNotIn("Target reference output:", after)

    def test_task_bytes_are_utf8_lf_only_and_have_no_terminal_lf(self) -> None:
        for mode in EXPERIMENT.stage_b_prompt_modes:
            with self.subTest(mode=mode):
                rendered = self.render("T01", mode)
                rendered.decode("utf-8", errors="strict")
                self.assertNotIn(b"\r", rendered)
                self.assertFalse(rendered.endswith(b"\n"))

    def test_golden_nonleaking_prompt_fixtures_have_pinned_lengths_and_hashes(self) -> None:
        fixtures = {
            "W01_direct_compute.txt": (4013, "c7a9e23877e41e3659adcc4d2de5a1c625da5d81669419ac54666a3cfae5f9f8"),
            "T01_label_scaffold.txt": (4388, "96cfdd7383985d0e8799d026ecc4a446bcedc8681e5ae26a52500096ed1e17a3"),
            "T01_one_shot_transfer.txt": (6185, "5bff2152024fa9fc0b7a3128c3f702d657811c89ef910dde4a58d88b48ddc527"),
        }
        for name, (wanted_length, wanted_hash) in fixtures.items():
            with self.subTest(name=name):
                sentence_id, prompt_mode = name.removesuffix(".txt").split("_", 1)
                generated = self.render(sentence_id, prompt_mode)
                fixture = (ROOT / "lab" / "fixtures" / "evolution_2" / "prompts" / name).read_bytes()
                self.assertEqual(wanted_length, len(fixture))
                self.assertEqual(wanted_hash, hashlib.sha256(fixture).hexdigest())
                self.assertEqual(generated, fixture)

if __name__ == "__main__":
    unittest.main()
