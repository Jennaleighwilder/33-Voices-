import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import { computeVoices, validateSentence } from "./voices-engine.mjs";


const sentences = {
  W01: "Seven copper lanterns mark seven quiet boats before dawn.",
  T01: "Four silver rivers cross four old valleys before sunrise.",
  T02: "Signal 27 returns through amber gates, signal fades twice.",
  T03: "Mirrors catch bright storms; mirrors guide calm birds above.",
  T04: "At noon twelve quiet engines align; quiet bells answer west.",
  T05: "Echoes from red rooms meet blue roads; echoes return.",
};


for (const [sentenceId, sentence] of Object.entries(sentences)) {
  test(`browser oracle matches frozen Python fixture ${sentenceId}`, async () => {
    const expected = readFileSync(
      new URL(`../lab/fixtures/evolution_2/${sentenceId}_expected.txt`, import.meta.url),
      "ascii",
    ).split("\n");
    assert.deepEqual(await computeVoices(sentence), expected);
  });
}


test("oracle matches quote and backslash stress fixture", async () => {
  const sentence = 'Quote "mirror" wraps slash\\paths; mirror keeps commas, braces, semicolons.';
  const expected = readFileSync(
    new URL("../lab/fixtures/extreme/X10_expected.txt", import.meta.url),
    "ascii",
  ).split("\n");
  assert.deepEqual(await computeVoices(sentence), expected);
});


test("sentence validation enforces the frozen browser contract", () => {
  assert.equal(validateSentence("A man a plan a canal Panama").valid, true);
  assert.match(validateSentence("Every unique word stays separate here now.").errors.join(" "), /exactly one repeated/i);
  assert.match(validateSentence("Echo turns red; echo turns blue now.").errors.join(" "), /exactly one repeated/i);
  assert.match(validateSentence("Echo turns red; echo meets café blue.").errors.join(" "), /printable ASCII/i);
  assert.match(validateSentence("Echo turns red; echo\nmeets blue.").errors.join(" "), /one line/i);
  assert.match(validateSentence(`Echo ${"x".repeat(281)} echo meets blue roads.`).errors.join(" "), /280 bytes/i);
});
