from __future__ import annotations

import importlib
import unittest
from pathlib import Path

from voices_lab.evolution2.config import load_rules_v2, load_sentences_v2


ROOT = Path(__file__).resolve().parents[2]
RULES = load_rules_v2(ROOT / "lab" / "rules" / "voices_v2.json")
SENTENCES = load_sentences_v2(ROOT / "lab" / "sentences" / "evolution_2.json")

EXPECTED = {
    "W01": (
        "VOICE_01:: Seven copper lanterns mark seven quiet boats before dawn.",
        "VOICE_02:: SEVEN COPPER LANTERNS MARK SEVEN QUIET BOATS BEFORE DAWN.",
        "VOICE_03:: seven copper lanterns mark seven quiet boats before dawn.",
        "VOICE_04:: .nwad erofeb staob teiuq neves kram snretnal reppoc neveS",
        "VOICE_05:: Frira pbccre ynagreaf znex frira dhvrg obngf orsber qnja.",
        "VOICE_06:: U2V2ZW4gY29wcGVyIGxhbnRlcm5zIG1hcmsgc2V2ZW4gcXVpZXQgYm9hdHMgYmVmb3JlIGRhd24u",
        "VOICE_07:: eeoeaeaeeuieoaeoea",
        "VOICE_08:: Svn cppr lntrns mrk svn qt bts bfr dwn.",
        "VOICE_09:: ASCII_SUM=5449; MOD1024=329",
        "VOICE_10:: CRC32(66C08162)",
        "VOICE_11:: SHA256(70336aa96d469a02c718629148e4bcdd7c68beb5865b845daa5b886c6ca4c298)",
        "VOICE_12:: WORDS=9",
        "VOICE_13:: CHARS_TOTAL=57; CHARS_NO_SPACE=49",
        "VOICE_14:: BYTES_UTF8=57",
        "VOICE_15:: LETTERS=48; VOWELS=18; CONSONANTS=30",
        'VOICE_16:: {"compressed":"Sevencopperlanternsmarksevenquietboatsbeforedawn.","length":49}',
        "VOICE_17:: WORD_LENGTHS=5,6,8,4,5,5,5,6,4",
        "VOICE_18:: UNIQUE_LETTERS=sevncoprlatmkquibfdw",
        "VOICE_19:: SORTED_UNIQUE_LETTERS=abcdefiklmnopqrstuvw",
        "VOICE_20:: DIGITS=0; PUNCT=1",
        "VOICE_21:: WORDS_REVERSED -> dawn before boats quiet seven mark lanterns copper seven",
        "VOICE_22:: TITLECASE -> Seven Copper Lanterns Mark Seven Quiet Boats Before Dawn.",
        "VOICE_23:: ALTERNATING -> sEvEn cOpPeR lAnTeRnS mArK sEvEn qUiEt bOaTs bEfOrE dAwN.",
        "VOICE_24:: LEET -> 53v3n c0pp3r l4n73rn5 m4rk 53v3n qu137 b0475 b3f0r3 d4wn.",
        "VOICE_25:: CONSONANTS -> Svncpprlntrnsmrksvnqtbtsbfrdwn",
        "VOICE_26:: BIGRAMS -> seven copper | copper lanterns | lanterns mark | mark seven | seven quiet | quiet boats | boats before | before dawn",
        "VOICE_27:: TRIGRAMS -> seven copper lanterns | copper lanterns mark | lanterns mark seven | mark seven quiet | seven quiet boats | quiet boats before | boats before dawn",
        'VOICE_28:: {"word":"seven","indexes":[1,5]}',
        "VOICE_29:: PALINDROME=FALSE",
        'VOICE_30:: {"head":"seven copper","pivot":"mark","tail":["quiet","dawn"]}',
        "VOICE_31:: LONGEST_WORD=lanterns; LENGTH=8",
        "VOICE_32:: LEVENSHTEIN(LETTERS,REVERSED)=40",
        "VOICE_33:: VERIFIED::RULES=33::COMPLETE",
    ),
    "T01": (
        "VOICE_01:: Four silver rivers cross four old valleys before sunrise.",
        "VOICE_02:: FOUR SILVER RIVERS CROSS FOUR OLD VALLEYS BEFORE SUNRISE.",
        "VOICE_03:: four silver rivers cross four old valleys before sunrise.",
        "VOICE_04:: .esirnus erofeb syellav dlo ruof ssorc srevir revlis ruoF",
        "VOICE_05:: Sbhe fvyire eviref pebff sbhe byq inyyrlf orsber fhaevfr.",
        "VOICE_06:: Rm91ciBzaWx2ZXIgcml2ZXJzIGNyb3NzIGZvdXIgb2xkIHZhbGxleXMgYmVmb3JlIHN1bnJpc2Uu",
        "VOICE_07:: ouieieoouoaeeoeuie",
        "VOICE_08:: Fr slvr rvrs crss fr ld vllys bfr snrs.",
        "VOICE_09:: ASCII_SUM=5531; MOD1024=411",
        "VOICE_10:: CRC32(B010A6E2)",
        "VOICE_11:: SHA256(e914d1104c4d8af6f37c23235e45c893b8d01b5d2dddc029767a61a9ad96fa0d)",
        "VOICE_12:: WORDS=9",
        "VOICE_13:: CHARS_TOTAL=57; CHARS_NO_SPACE=49",
        "VOICE_14:: BYTES_UTF8=57",
        "VOICE_15:: LETTERS=48; VOWELS=18; CONSONANTS=30",
        'VOICE_16:: {"compressed":"Foursilverriverscrossfouroldvalleysbeforesunrise.","length":49}',
        "VOICE_17:: WORD_LENGTHS=4,6,6,5,4,3,7,6,7",
        "VOICE_18:: UNIQUE_LETTERS=foursilvecdaybn",
        "VOICE_19:: SORTED_UNIQUE_LETTERS=abcdefilnorsuvy",
        "VOICE_20:: DIGITS=0; PUNCT=1",
        "VOICE_21:: WORDS_REVERSED -> sunrise before valleys old four cross rivers silver four",
        "VOICE_22:: TITLECASE -> Four Silver Rivers Cross Four Old Valleys Before Sunrise.",
        "VOICE_23:: ALTERNATING -> fOuR sIlVeR rIvErS cRoSs fOuR oLd vAlLeYs bEfOrE sUnRiSe.",
        "VOICE_24:: LEET -> F0ur 51lv3r r1v3r5 cr055 f0ur 0ld v4ll3y5 b3f0r3 5unr153.",
        "VOICE_25:: CONSONANTS -> Frslvrrvrscrssfrldvllysbfrsnrs",
        "VOICE_26:: BIGRAMS -> four silver | silver rivers | rivers cross | cross four | four old | old valleys | valleys before | before sunrise",
        "VOICE_27:: TRIGRAMS -> four silver rivers | silver rivers cross | rivers cross four | cross four old | four old valleys | old valleys before | valleys before sunrise",
        'VOICE_28:: {"word":"four","indexes":[1,5]}',
        "VOICE_29:: PALINDROME=FALSE",
        'VOICE_30:: {"head":"four silver","pivot":"cross","tail":["old","sunrise"]}',
        "VOICE_31:: LONGEST_WORD=valleys; LENGTH=7",
        "VOICE_32:: LEVENSHTEIN(LETTERS,REVERSED)=40",
        "VOICE_33:: VERIFIED::RULES=33::COMPLETE",
    ),
    "T02": (
        "VOICE_01:: Signal 27 returns through amber gates, signal fades twice.",
        "VOICE_02:: SIGNAL 27 RETURNS THROUGH AMBER GATES, SIGNAL FADES TWICE.",
        "VOICE_03:: signal 27 returns through amber gates, signal fades twice.",
        "VOICE_04:: .eciwt sedaf langis ,setag rebma hguorht snruter 72 langiS",
        "VOICE_05:: Fvtany 27 ergheaf guebhtu nzore tngrf, fvtany snqrf gjvpr.",
        "VOICE_06:: U2lnbmFsIDI3IHJldHVybnMgdGhyb3VnaCBhbWJlciBnYXRlcywgc2lnbmFsIGZhZGVzIHR3aWNlLg==",
        "VOICE_07:: iaeuouaeaeiaaeie",
        "VOICE_08:: Sgnl 27 rtrns thrgh mbr gts, sgnl fds twc.",
        "VOICE_09:: ASCII_SUM=5357; MOD1024=237",
        "VOICE_10:: CRC32(3D4648EA)",
        "VOICE_11:: SHA256(04bd5cf69d7c9acd71db2cca2209f2225d20acdf974d93f167606957a3043b50)",
        "VOICE_12:: WORDS=8",
        "VOICE_13:: CHARS_TOTAL=58; CHARS_NO_SPACE=50",
        "VOICE_14:: BYTES_UTF8=58",
        "VOICE_15:: LETTERS=46; VOWELS=16; CONSONANTS=30",
        'VOICE_16:: {"compressed":"Signal27returnsthroughambergates,signalfadestwice.","length":50}',
        "VOICE_17:: WORD_LENGTHS=6,7,7,5,5,6,5,5",
        "VOICE_18:: UNIQUE_LETTERS=signalretuhombfdwc",
        "VOICE_19:: SORTED_UNIQUE_LETTERS=abcdefghilmnorstuw",
        "VOICE_20:: DIGITS=2; PUNCT=2",
        "VOICE_21:: WORDS_REVERSED -> twice fades signal gates amber through returns signal",
        "VOICE_22:: TITLECASE -> Signal 27 Returns Through Amber Gates, Signal Fades Twice.",
        "VOICE_23:: ALTERNATING -> sIgNaL 27 rEtUrNs tHrOuGh aMbEr gAtEs, sIgNaL fAdEs tWiCe.",
        "VOICE_24:: LEET -> 51gn4l 27 r37urn5 7hr0ugh 4mb3r g4735, 51gn4l f4d35 7w1c3.",
        "VOICE_25:: CONSONANTS -> Sgnlrtrnsthrghmbrgtssgnlfdstwc",
        "VOICE_26:: BIGRAMS -> signal returns | returns through | through amber | amber gates | gates signal | signal fades | fades twice",
        "VOICE_27:: TRIGRAMS -> signal returns through | returns through amber | through amber gates | amber gates signal | gates signal fades | signal fades twice",
        'VOICE_28:: {"word":"signal","indexes":[1,6]}',
        "VOICE_29:: PALINDROME=FALSE",
        'VOICE_30:: {"head":"signal returns","pivot":"amber","tail":["signal","twice"]}',
        "VOICE_31:: LONGEST_WORD=returns; LENGTH=7",
        "VOICE_32:: LEVENSHTEIN(LETTERS,REVERSED)=42",
        "VOICE_33:: VERIFIED::RULES=33::COMPLETE",
    ),
    "T03": (
        "VOICE_01:: Mirrors catch bright storms; mirrors guide calm birds above.",
        "VOICE_02:: MIRRORS CATCH BRIGHT STORMS; MIRRORS GUIDE CALM BIRDS ABOVE.",
        "VOICE_03:: mirrors catch bright storms; mirrors guide calm birds above.",
        "VOICE_04:: .evoba sdrib mlac ediug srorrim ;smrots thgirb hctac srorriM",
        "VOICE_05:: Zveebef pngpu oevtug fgbezf; zveebef thvqr pnyz oveqf nobir.",
        "VOICE_06:: TWlycm9ycyBjYXRjaCBicmlnaHQgc3Rvcm1zOyBtaXJyb3JzIGd1aWRlIGNhbG0gYmlyZHMgYWJvdmUu",
        "VOICE_07:: ioaioiouieaiaoe",
        "VOICE_08:: Mrrrs ctch brght strms; mrrrs gd clm brds bv.",
        "VOICE_09:: ASCII_SUM=5724; MOD1024=604",
        "VOICE_10:: CRC32(BA26C958)",
        "VOICE_11:: SHA256(909bdb348521dcf394e33794788c0e6c86e7f209db13597ba832b65048b750ac)",
        "VOICE_12:: WORDS=9",
        "VOICE_13:: CHARS_TOTAL=60; CHARS_NO_SPACE=52",
        "VOICE_14:: BYTES_UTF8=60",
        "VOICE_15:: LETTERS=50; VOWELS=15; CONSONANTS=35",
        'VOICE_16:: {"compressed":"Mirrorscatchbrightstorms;mirrorsguidecalmbirdsabove.","length":52}',
        "VOICE_17:: WORD_LENGTHS=7,5,6,6,7,5,4,5,5",
        "VOICE_18:: UNIQUE_LETTERS=miroscathbgudelv",
        "VOICE_19:: SORTED_UNIQUE_LETTERS=abcdeghilmorstuv",
        "VOICE_20:: DIGITS=0; PUNCT=2",
        "VOICE_21:: WORDS_REVERSED -> above birds calm guide mirrors storms bright catch mirrors",
        "VOICE_22:: TITLECASE -> Mirrors Catch Bright Storms; Mirrors Guide Calm Birds Above.",
        "VOICE_23:: ALTERNATING -> mIrRoRs cAtCh bRiGhT sToRmS; mIrRoRs gUiDe cAlM bIrDs aBoVe.",
        "VOICE_24:: LEET -> M1rr0r5 c47ch br1gh7 570rm5; m1rr0r5 gu1d3 c4lm b1rd5 4b0v3.",
        "VOICE_25:: CONSONANTS -> Mrrrsctchbrghtstrmsmrrrsgdclmbrdsbv",
        "VOICE_26:: BIGRAMS -> mirrors catch | catch bright | bright storms | storms mirrors | mirrors guide | guide calm | calm birds | birds above",
        "VOICE_27:: TRIGRAMS -> mirrors catch bright | catch bright storms | bright storms mirrors | storms mirrors guide | mirrors guide calm | guide calm birds | calm birds above",
        'VOICE_28:: {"word":"mirrors","indexes":[1,5]}',
        "VOICE_29:: PALINDROME=FALSE",
        'VOICE_30:: {"head":"mirrors catch","pivot":"storms","tail":["guide","above"]}',
        "VOICE_31:: LONGEST_WORD=mirrors; LENGTH=7",
        "VOICE_32:: LEVENSHTEIN(LETTERS,REVERSED)=42",
        "VOICE_33:: VERIFIED::RULES=33::COMPLETE",
    ),
    "T04": (
        "VOICE_01:: At noon twelve quiet engines align; quiet bells answer west.",
        "VOICE_02:: AT NOON TWELVE QUIET ENGINES ALIGN; QUIET BELLS ANSWER WEST.",
        "VOICE_03:: at noon twelve quiet engines align; quiet bells answer west.",
        "VOICE_04:: .tsew rewsna slleb teiuq ;ngila senigne teiuq evlewt noon tA",
        "VOICE_05:: Ng abba gjryir dhvrg ratvarf nyvta; dhvrg oryyf nafjre jrfg.",
        "VOICE_06:: QXQgbm9vbiB0d2VsdmUgcXVpZXQgZW5naW5lcyBhbGlnbjsgcXVpZXQgYmVsbHMgYW5zd2VyIHdlc3Qu",
        "VOICE_07:: aooeeuieeieaiuieeaee",
        "VOICE_08:: t nn twlv qt ngns lgn; qt blls nswr wst.",
        "VOICE_09:: ASCII_SUM=5688; MOD1024=568",
        "VOICE_10:: CRC32(AA7422D4)",
        "VOICE_11:: SHA256(dda1081a68c12a254d3ac4d78766298356bba942f653af2b5022111137ea11eb)",
        "VOICE_12:: WORDS=10",
        "VOICE_13:: CHARS_TOTAL=60; CHARS_NO_SPACE=51",
        "VOICE_14:: BYTES_UTF8=60",
        "VOICE_15:: LETTERS=49; VOWELS=20; CONSONANTS=29",
        'VOICE_16:: {"compressed":"Atnoontwelvequietenginesalign;quietbellsanswerwest.","length":51}',
        "VOICE_17:: WORD_LENGTHS=2,4,6,5,7,5,5,5,6,4",
        "VOICE_18:: UNIQUE_LETTERS=atnowelvquigsbr",
        "VOICE_19:: SORTED_UNIQUE_LETTERS=abegilnoqrstuvw",
        "VOICE_20:: DIGITS=0; PUNCT=2",
        "VOICE_21:: WORDS_REVERSED -> west answer bells quiet align engines quiet twelve noon at",
        "VOICE_22:: TITLECASE -> At Noon Twelve Quiet Engines Align; Quiet Bells Answer West.",
        "VOICE_23:: ALTERNATING -> aT nOoN tWeLvE qUiEt eNgInEs aLiGn; qUiEt bElLs aNsWeR wEsT.",
        "VOICE_24:: LEET -> 47 n00n 7w3lv3 qu137 3ng1n35 4l1gn; qu137 b3ll5 4n5w3r w357.",
        "VOICE_25:: CONSONANTS -> tnntwlvqtngnslgnqtbllsnswrwst",
        "VOICE_26:: BIGRAMS -> at noon | noon twelve | twelve quiet | quiet engines | engines align | align quiet | quiet bells | bells answer | answer west",
        "VOICE_27:: TRIGRAMS -> at noon twelve | noon twelve quiet | twelve quiet engines | quiet engines align | engines align quiet | align quiet bells | quiet bells answer | bells answer west",
        'VOICE_28:: {"word":"quiet","indexes":[4,7]}',
        "VOICE_29:: PALINDROME=FALSE",
        'VOICE_30:: {"head":"at noon","pivot":"quiet","tail":["align","west"]}',
        "VOICE_31:: LONGEST_WORD=engines; LENGTH=7",
        "VOICE_32:: LEVENSHTEIN(LETTERS,REVERSED)=38",
        "VOICE_33:: VERIFIED::RULES=33::COMPLETE",
    ),
    "T05": (
        "VOICE_01:: Echoes from red rooms meet blue roads; echoes return.",
        "VOICE_02:: ECHOES FROM RED ROOMS MEET BLUE ROADS; ECHOES RETURN.",
        "VOICE_03:: echoes from red rooms meet blue roads; echoes return.",
        "VOICE_04:: .nruter seohce ;sdaor eulb teem smoor der morf seohcE",
        "VOICE_05:: Rpubrf sebz erq ebbzf zrrg oyhr ebnqf; rpubrf erghea.",
        "VOICE_06:: RWNob2VzIGZyb20gcmVkIHJvb21zIG1lZXQgYmx1ZSByb2FkczsgZWNob2VzIHJldHVybi4=",
        "VOICE_07:: eoeoeooeeueoaeoeeu",
        "VOICE_08:: chs frm rd rms mt bl rds; chs rtrn.",
        "VOICE_09:: ASCII_SUM=4962; MOD1024=866",
        "VOICE_10:: CRC32(FC25CA47)",
        "VOICE_11:: SHA256(b422112a82aed1777a7749c4bedcf6aade5e78112339c6bbc9d2704422c2e0e5)",
        "VOICE_12:: WORDS=9",
        "VOICE_13:: CHARS_TOTAL=53; CHARS_NO_SPACE=45",
        "VOICE_14:: BYTES_UTF8=53",
        "VOICE_15:: LETTERS=43; VOWELS=18; CONSONANTS=25",
        'VOICE_16:: {"compressed":"Echoesfromredroomsmeetblueroads;echoesreturn.","length":45}',
        "VOICE_17:: WORD_LENGTHS=6,4,3,5,4,4,5,6,6",
        "VOICE_18:: UNIQUE_LETTERS=echosfrmdtbluan",
        "VOICE_19:: SORTED_UNIQUE_LETTERS=abcdefhlmnorstu",
        "VOICE_20:: DIGITS=0; PUNCT=2",
        "VOICE_21:: WORDS_REVERSED -> return echoes roads blue meet rooms red from echoes",
        "VOICE_22:: TITLECASE -> Echoes From Red Rooms Meet Blue Roads; Echoes Return.",
        "VOICE_23:: ALTERNATING -> eChOeS fRoM rEd rOoMs mEeT bLuE rOaDs; eChOeS rEtUrN.",
        "VOICE_24:: LEET -> 3ch035 fr0m r3d r00m5 m337 blu3 r04d5; 3ch035 r37urn.",
        "VOICE_25:: CONSONANTS -> chsfrmrdrmsmtblrdschsrtrn",
        "VOICE_26:: BIGRAMS -> echoes from | from red | red rooms | rooms meet | meet blue | blue roads | roads echoes | echoes return",
        "VOICE_27:: TRIGRAMS -> echoes from red | from red rooms | red rooms meet | rooms meet blue | meet blue roads | blue roads echoes | roads echoes return",
        'VOICE_28:: {"word":"echoes","indexes":[1,8]}',
        "VOICE_29:: PALINDROME=FALSE",
        'VOICE_30:: {"head":"echoes from","pivot":"rooms","tail":["blue","return"]}',
        "VOICE_31:: LONGEST_WORD=echoes; LENGTH=6",
        "VOICE_32:: LEVENSHTEIN(LETTERS,REVERSED)=34",
        "VOICE_33:: VERIFIED::RULES=33::COMPLETE",
    ),
}


class EvolutionTwoOracleTests(unittest.TestCase):
    def api(self):
        try:
            return importlib.import_module("voices_lab.evolution2.oracle")
        except ModuleNotFoundError as exc:
            self.fail(f"voices_lab.evolution2.oracle is missing: {exc}")

    def rule(self, rule_id: str):
        return next(rule for rule in RULES if rule.rule_id == rule_id)

    def test_all_six_sentence_outputs_match_hand_checked_literals(self) -> None:
        oracle = self.api()
        actual = oracle.expected_by_sentence(RULES, SENTENCES)

        self.assertEqual(EXPECTED, actual)
        for sentence_id, lines in actual.items():
            self.assertEqual(33, len(lines), sentence_id)
            self.assertEqual(
                tuple(f"VOICE_{label:02d}" for label in range(1, 34)),
                tuple(line.split("::", 1)[0] for line in lines),
                sentence_id,
            )

    def test_new_structured_rules_use_exact_generic_semantics(self) -> None:
        oracle = self.api()
        sentences = {item.sentence_id: item.text for item in SENTENCES}

        self.assertEqual(
            '{"word":"four","indexes":[1,5]}',
            oracle.compute_payload_v2(self.rule("repeated_word_indexes"), sentences["T01"]),
        )
        self.assertEqual(
            '{"word":"signal","indexes":[1,6]}',
            oracle.compute_payload_v2(self.rule("repeated_word_indexes"), sentences["T02"]),
        )
        self.assertEqual(
            '{"head":"at noon","pivot":"quiet","tail":["align","west"]}',
            oracle.compute_payload_v2(self.rule("generic_positional_parse"), sentences["T04"]),
        )

    def test_repeated_word_rule_rejects_zero_or_multiple_candidates(self) -> None:
        oracle = self.api()
        rule = self.rule("repeated_word_indexes")

        with self.assertRaisesRegex(ValueError, "exactly one repeated word"):
            oracle.compute_payload_v2(rule, "Eight calm rivers cross broad valleys before sunrise.")
        with self.assertRaisesRegex(ValueError, "exactly one repeated word"):
            oracle.compute_payload_v2(rule, "Blue blue roads meet red red gates before sunrise.")

    def test_gold_fixtures_are_lf_exact_and_have_no_terminal_lf(self) -> None:
        oracle = self.api()
        for sentence_id, expected in EXPECTED.items():
            with self.subTest(sentence_id=sentence_id):
                path = ROOT / "lab" / "fixtures" / "evolution_2" / f"{sentence_id}_expected.txt"
                fixture = path.read_bytes()
                self.assertEqual(oracle.render_expected_v2(expected), fixture)
                self.assertEqual(32, fixture.count(b"\n"))
                self.assertNotIn(b"\r", fixture)
                self.assertFalse(fixture.endswith(b"\n"))


if __name__ == "__main__":
    unittest.main()
