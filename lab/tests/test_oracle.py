from __future__ import annotations

import importlib
import hashlib
import unittest
from pathlib import Path

from voices_lab.config import load_experiment, load_rules


ROOT = Path(__file__).resolve().parents[2]
RULES = load_rules(ROOT / "lab" / "rules" / "voices_v1.json")
EXPERIMENT = load_experiment(ROOT / "lab" / "experiments" / "evolution_1.json")
FIXTURE_PATH = ROOT / "lab" / "fixtures" / "expected_33_lines.txt"


EXPECTED_LINES = (
    "VOICE_01:: The Mirror Protocol binds origin and reflection into coherent signal.",
    "VOICE_02:: THE MIRROR PROTOCOL BINDS ORIGIN AND REFLECTION INTO COHERENT SIGNAL.",
    "VOICE_03:: the mirror protocol binds origin and reflection into coherent signal.",
    "VOICE_04:: .langis tnerehoc otni noitcelfer dna nigiro sdnib locotorP rorriM ehT",
    "VOICE_05:: Gur Zveebe Cebgbpby ovaqf bevtva naq ersyrpgvba vagb pburerag fvtany.",
    "VOICE_06:: VGhlIE1pcnJvciBQcm90b2NvbCBiaW5kcyBvcmlnaW4gYW5kIHJlZmxlY3Rpb24gaW50byBjb2hlcmVudCBzaWduYWwu",
    "VOICE_07:: eiooooioiiaeeioiooeeia",
    "VOICE_08:: Th Mrrr Prtcl bnds rgn nd rflctn nt chrnt sgnl.",
    "VOICE_09:: ASCII_SUM=6594; MOD1024=450",
    "VOICE_10:: CRC32(E7B36EC8)",
    "VOICE_11:: SHA256(4923b0d4c00d7e257364dca72d65ddda75617600a27832317f6a24525ba802cf)",
    "VOICE_12:: WORDS=10",
    "VOICE_13:: CHARS_TOTAL=69; CHARS_NO_SPACE=60",
    "VOICE_14:: BYTES_UTF8=69",
    "VOICE_15:: LETTERS=59; VOWELS=22; CONSONANTS=37",
    "VOICE_16:: {\"compressed\":\"TheMirrorProtocolbindsoriginandreflectionintocoherentsignal.\",\"length\":60}",
    "VOICE_17:: WORD_LENGTHS=3,6,8,5,6,3,10,4,8,6",
    "VOICE_18:: UNIQUE_LETTERS=themiropclbndsgaf",
    "VOICE_19:: SORTED_UNIQUE_LETTERS=abcdefghilmnoprst",
    "VOICE_20:: DIGITS=0; PUNCT=1",
    "VOICE_21:: WORDS_REVERSED -> signal coherent into reflection and origin binds protocol mirror the",
    "VOICE_22:: TITLECASE -> The Mirror Protocol Binds Origin And Reflection Into Coherent Signal.",
    "VOICE_23:: ALTERNATING -> tHe mIrRoR pRoToCoL bInDs oRiGiN aNd rEfLeCtIoN iNtO cOhErEnT sIgNaL.",
    "VOICE_24:: LEET -> 7h3 M1rr0r Pr070c0l b1nd5 0r1g1n 4nd r3fl3c710n 1n70 c0h3r3n7 51gn4l.",
    "VOICE_25:: CONSONANTS -> ThMrrrPrtclbndsrgnndrflctnntchrntsgnl",
    "VOICE_26:: BIGRAMS -> the mirror | mirror protocol | protocol binds | binds origin | origin and | and reflection | reflection into | into coherent | coherent signal",
    "VOICE_27:: TRIGRAMS -> the mirror protocol | mirror protocol binds | protocol binds origin | binds origin and | origin and reflection | and reflection into | reflection into coherent | into coherent signal",
    "VOICE_28:: {\"origin_index\":5,\"reflection_index\":7}",
    "VOICE_29:: PALINDROME=FALSE",
    "VOICE_30:: {\"subject\":\"Mirror Protocol\",\"verb\":\"binds\",\"objects\":[\"origin\",\"reflection\"]}",
    "VOICE_31:: LONGEST_WORD=reflection; LENGTH=10",
    "VOICE_32:: LEVENSHTEIN(LETTERS,REVERSED)=44",
    "VOICE_33:: VERIFIED::RULES=33::COMPLETE",
)


class OracleTests(unittest.TestCase):
    def api(self):
        try:
            return importlib.import_module("voices_lab.oracle")
        except ModuleNotFoundError as exc:
            self.fail(f"voices_lab.oracle is missing: {exc}")

    def rule(self, rule_id: str):
        return next(rule for rule in RULES if rule.rule_id == rule_id)

    def test_all_33_outputs_match_hand_checked_literals(self) -> None:
        oracle = self.api()

        actual = oracle.compute_all(RULES, EXPERIMENT.base_sentence)

        self.assertEqual(EXPECTED_LINES, actual)
        self.assertEqual(33, len(actual))

    def test_rendered_output_uses_lf_and_has_no_terminal_lf(self) -> None:
        oracle = self.api()

        rendered = oracle.render_expected(EXPECTED_LINES)

        self.assertEqual(32, rendered.count(b"\n"))
        self.assertNotIn(b"\r", rendered)
        self.assertFalse(rendered.endswith(b"\n"))
        self.assertEqual(EXPECTED_LINES[0].encode("ascii"), rendered.splitlines()[0])

    def test_golden_fixture_matches_oracle_and_pinned_hash(self) -> None:
        oracle = self.api()
        fixture = FIXTURE_PATH.read_bytes()

        self.assertEqual(2269, len(fixture))
        self.assertEqual(
            "7b442507e4cd10921985ed882e9ad7cfbab471ddb84e7d9e61d33f6ad3062846",
            hashlib.sha256(fixture).hexdigest(),
        )
        self.assertEqual(oracle.render_expected(EXPECTED_LINES), fixture)

    def test_empty_and_one_word_inputs_have_defined_count_and_sequence_outputs(self) -> None:
        oracle = self.api()

        self.assertEqual("", oracle.compute_payload(self.rule("identity"), ""))
        self.assertEqual("WORDS=0", oracle.compute_payload(self.rule("word_count"), ""))
        self.assertEqual("LONGEST_WORD=; LENGTH=0", oracle.compute_payload(self.rule("longest_word"), ""))
        self.assertEqual("BIGRAMS -> ", oracle.compute_payload(self.rule("bigrams"), "Solo"))
        self.assertEqual("TRIGRAMS -> ", oracle.compute_payload(self.rule("trigrams"), "Solo"))

    def test_word_and_character_rules_follow_ascii_definitions(self) -> None:
        oracle = self.api()
        text = "A  yE! 2"

        self.assertEqual("WORDS=2", oracle.compute_payload(self.rule("word_count"), text))
        self.assertEqual(
            "LETTERS=3; VOWELS=2; CONSONANTS=1",
            oracle.compute_payload(self.rule("letter_counts"), text),
        )
        self.assertEqual(
            "DIGITS=1; PUNCT=1",
            oracle.compute_payload(self.rule("digit_punctuation_counts"), text),
        )
        self.assertEqual("CONSONANTS -> y", oracle.compute_payload(self.rule("consonants"), text))

    def test_case_and_leet_rules_reset_or_preserve_exactly(self) -> None:
        oracle = self.api()
        text = "mIXed caSE!"

        self.assertEqual(
            "TITLECASE -> Mixed Case!",
            oracle.compute_payload(self.rule("titlecase"), text),
        )
        self.assertEqual(
            "ALTERNATING -> mIxEd cAsE!",
            oracle.compute_payload(self.rule("alternating_case"), text),
        )
        self.assertEqual(
            "LEET -> m1X3d c453!",
            oracle.compute_payload(self.rule("leet"), text),
        )

    def test_first_longest_word_wins_ties_and_ascii_boundaries_are_preserved(self) -> None:
        oracle = self.api()

        self.assertEqual(
            "LONGEST_WORD=alpha; LENGTH=5",
            oracle.compute_payload(self.rule("longest_word"), "Alpha bravo"),
        )
        self.assertEqual("\x00~", oracle.compute_payload(self.rule("identity"), "\x00~"))
        self.assertEqual(
            "ASCII_SUM=126; MOD1024=126",
            oracle.compute_payload(self.rule("ascii_sum_mod1024"), "\x00~"),
        )


if __name__ == "__main__":
    unittest.main()
