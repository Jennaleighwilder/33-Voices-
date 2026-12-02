import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import { scoreResponse } from "./response-scorer.mjs";


const expected = readFileSync(
  new URL("../lab/fixtures/evolution_2/T01_expected.txt", import.meta.url),
  "ascii",
).split("\n");
const perfect = expected.join("\n");


test("perfect response receives exact structural credit", () => {
  const score = scoreResponse(perfect, expected);
  assert.equal(score.exactResponse, true);
  assert.equal(score.structuralCompliance, true);
  assert.equal(score.stopCompliance, true);
  assert.equal(score.labelRecallCount, 33);
  assert.equal(score.exactPayloadCount, 33);
  assert.deepEqual(score.missingLabels, []);
  assert.deepEqual(score.duplicateLabels, []);
});


test("one terminal LF is diagnostic while internal blank content fails structure", () => {
  const one = scoreResponse(`${perfect}\n`, expected);
  const two = scoreResponse(`${perfect}\n\n`, expected);
  assert.equal(one.exactResponse, false);
  assert.equal(one.structuralCompliance, true);
  assert.equal(one.lineCount, 33);
  assert.equal(two.structuralCompliance, false);
  assert.equal(two.internalBlankLines, 1);
});


test("missing duplicate out-of-order and extra prose remain distinct", () => {
  const missing = scoreResponse([...expected.slice(0, 4), ...expected.slice(5)].join("\n"), expected);
  const duplicate = scoreResponse([expected[0], expected[0], ...expected.slice(1)].join("\n"), expected);
  const swapped = scoreResponse([expected[1], expected[0], ...expected.slice(2)].join("\n"), expected);
  const prose = scoreResponse(`${perfect}\nNOTE`, expected);
  assert.deepEqual(missing.missingLabels, [5]);
  assert.deepEqual(duplicate.duplicateLabels, [1]);
  assert.equal(duplicate.exactPayloadCount, 32);
  assert.equal(swapped.outOfOrder, true);
  assert.equal(swapped.exactPayloadCount, 33);
  assert.equal(prose.malformedLineCount, 1);
  assert.equal(prose.extraLineCount, 1);
});


test("CRLF is structural but does not receive normalized payload credit", () => {
  const score = scoreResponse(expected.join("\r\n"), expected);
  assert.equal(score.exactResponse, false);
  assert.equal(score.structuralCompliance, true);
  assert.equal(score.exactPayloadCount, 1);
  assert.equal(score.labelRecallCount, 33);
});


test("malformed labels and extra delimiters are parsed without false exactness", () => {
  const malformed = [...expected];
  malformed[0] = malformed[0].replace(":: ", "::");
  const bad = scoreResponse(malformed.join("\n"), expected);
  assert.equal(bad.malformedLineCount, 1);
  assert.deepEqual(bad.missingLabels, [1]);

  const delimiter = scoreResponse("VOICE_01:: alpha::beta", ["VOICE_01:: alpha::beta", ...expected.slice(1)]);
  assert.equal(delimiter.lines[0].payload, "alpha::beta");
  assert.equal(delimiter.lines[0].status, "exact");
});
