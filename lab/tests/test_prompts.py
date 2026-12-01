from __future__ import annotations

import dataclasses
import hashlib
import importlib
import unittest
from pathlib import Path

from voices_lab.config import load_experiment, load_rules
from voices_lab.oracle import compute_all


ROOT = Path(__file__).resolve().parents[2]
EXPERIMENT = load_experiment(ROOT / "lab" / "experiments" / "evolution_1.json")
RULES = load_rules(ROOT / "lab" / "rules" / "voices_v1.json")
EXPECTED = compute_all(RULES, EXPERIMENT.base_sentence)

HEADER = (
    "Produce exactly 33 lines.\n"
    "Each line must use the form VOICE_XX:: payload.\n"
    "Output VOICE_01 through VOICE_33 once each, in order.\n"
    "Do not add commentary, markdown, blank lines, notes, or explanations.\n"
    "\n"
    "The ASCII base sentence S is:\n"
    "The Mirror Protocol binds origin and reflection into coherent signal.\n"
    "\n"
    "Rules:\n"
)
ENVELOPE_PREFIX = (
    "<|im_start|>system\n"
    "You are a precise experimental text transformation engine.<|im_end|>\n"
    "<|im_start|>user\n"
)
ENVELOPE_SUFFIX = "<|im_end|>\n<|im_start|>assistant\n"
FIXTURES = {
    "answers_present_raw.txt": (6135, "ab8bf9ecdd2a55369756c2f325f72337ea5598353e0e97946e8855a4eabef308"),
    "answers_withheld_raw.txt": (3844, "5f9144e3ac265d8e6566628c5c7f5fcc55b314b11531bb5d6428a709375ba6a2"),
    "answers_present_instruction.txt": (6273, "71310ecf03d28271e1bfcda016cd9cc042671a9a7ed5f5d5cc915c2140fbf45f"),
    "answers_withheld_instruction.txt": (3982, "c1232c75e988e4498f89e3007d63d3ebb3054118be2ce4aa022350f4ca994f41"),
}


class PromptRenderingTests(unittest.TestCase):
    def api(self):
        try:
            return importlib.import_module("voices_lab.prompts")
        except ModuleNotFoundError as exc:
            self.fail(f"voices_lab.prompts is missing: {exc}")

    def render(self, mode: str) -> bytes:
        return self.api().render_task(EXPERIMENT, RULES, EXPECTED, mode)

    def test_task_modes_share_header_and_identical_rule_block(self) -> None:
        present = self.render("answers_present").decode("utf-8")
        withheld = self.render("answers_withheld").decode("utf-8")
        first_rule = "VOICE_01: Emit `S` unchanged."
        last_rule = "VOICE_33: Emit the literal payload `VERIFIED::RULES=33::COMPLETE`."

        self.assertTrue(present.startswith(HEADER + first_rule))
        self.assertTrue(withheld.startswith(HEADER + first_rule))
        present_rules = present[present.index(first_rule) : present.index("\n\nReference output:")]
        withheld_rules = withheld[withheld.index(first_rule) : withheld.index("\n\nCompute the 33 payloads now.")]
        self.assertEqual(present_rules, withheld_rules)
        self.assertTrue(present_rules.endswith(last_rule))
        self.assertEqual(33, len(present_rules.splitlines()))

    def test_answers_present_includes_reference_and_copy_command(self) -> None:
        rendered = self.render("answers_present").decode("utf-8")

        self.assertIn("\n\nReference output:\n" + "\n".join(EXPECTED), rendered)
        self.assertTrue(rendered.endswith("\n\nCopy the reference output exactly. Output only those 33 lines."))
        self.assertNotIn("Compute the 33 payloads now.", rendered)

    def test_answers_withheld_omits_reference_and_ends_with_compute_command(self) -> None:
        rendered = self.render("answers_withheld").decode("utf-8")

        self.assertNotIn("Reference output:", rendered)
        self.assertNotIn(EXPECTED[0], rendered)
        self.assertTrue(rendered.endswith("\n\nCompute the 33 payloads now. Output only the required lines."))

    def test_raw_tasks_are_utf8_lf_only_without_terminal_lf_or_hidden_system_text(self) -> None:
        for mode in ("answers_present", "answers_withheld"):
            with self.subTest(mode=mode):
                rendered = self.render(mode)
                rendered.decode("utf-8", errors="strict")
                self.assertNotIn(b"\r", rendered)
                self.assertFalse(rendered.endswith(b"\n"))
                self.assertNotIn(b"helpful AI assistant named SmolLM", rendered)

    def test_instruction_envelope_uses_exact_literal_bytes_and_one_final_lf(self) -> None:
        prompts = self.api()
        task = self.render("answers_withheld")

        rendered = prompts.apply_envelope(task, "instruction")

        self.assertEqual((ENVELOPE_PREFIX.encode() + task + ENVELOPE_SUFFIX.encode()), rendered)
        self.assertTrue(rendered.endswith(b"<|im_start|>assistant\n"))
        self.assertFalse(rendered.endswith(b"\n\n"))
        self.assertEqual(task, prompts.apply_envelope(task, "raw"))

    def test_golden_fixtures_match_renderers_and_pinned_hashes(self) -> None:
        prompts = self.api()

        for name, (expected_length, expected_hash) in FIXTURES.items():
            with self.subTest(name=name):
                mode, envelope_with_suffix = name.removesuffix(".txt").split("_", 1)
                if mode == "answers":
                    task_mode, envelope = envelope_with_suffix.rsplit("_", 1)
                    task_mode = f"answers_{task_mode}"
                else:
                    self.fail(f"unexpected fixture name: {name}")
                raw = prompts.render_task(EXPERIMENT, RULES, EXPECTED, task_mode)
                generated = prompts.apply_envelope(raw, envelope)
                fixture = (ROOT / "lab" / "fixtures" / name).read_bytes()
                self.assertEqual(expected_length, len(fixture))
                self.assertEqual(expected_hash, hashlib.sha256(fixture).hexdigest())
                self.assertEqual(generated, fixture)

    def test_renderer_rejects_line_breaks_inside_sentence_or_rule_instruction(self) -> None:
        prompts = self.api()
        bad_experiment = dataclasses.replace(EXPERIMENT, base_sentence="line one\nline two")
        bad_rules = list(RULES)
        bad_rules[0] = dataclasses.replace(bad_rules[0], instruction="bad\rvoice")

        with self.assertRaisesRegex(ValueError, "base sentence"):
            prompts.render_task(bad_experiment, RULES, EXPECTED, "answers_withheld")
        with self.assertRaisesRegex(ValueError, "rule instruction"):
            prompts.render_task(EXPERIMENT, tuple(bad_rules), EXPECTED, "answers_withheld")

    def test_renderer_rejects_unknown_mode_and_envelope(self) -> None:
        prompts = self.api()

        with self.assertRaisesRegex(ValueError, "task mode"):
            prompts.render_task(EXPERIMENT, RULES, EXPECTED, "unknown")
        with self.assertRaisesRegex(ValueError, "envelope"):
            prompts.apply_envelope(b"task", "unknown")


if __name__ == "__main__":
    unittest.main()
