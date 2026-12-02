import assert from "node:assert/strict";
import test from "node:test";

import { buildDirectComputePrompt, formatPercent, replayOptionLabel } from "./live-lab.mjs";


const rules = Array.from({ length: 33 }, (_, index) => ({
  label: index + 1,
  instruction: `Rule ${index + 1}`,
}));


test("direct-compute prompt contains the sentence, all rules, and strict output boundary", () => {
  const prompt = buildDirectComputePrompt("Alpha beta gamma alpha delta epsilon.", rules);
  assert.match(prompt, /^Produce exactly 33 lines\./);
  assert.match(prompt, /Target sentence:\nCUSTOM: Alpha beta gamma alpha delta epsilon\./);
  assert.match(prompt, /Rule catalog: voices-lab\.rules\.v2/);
  assert.match(prompt, /VOICE_01: Rule 1/);
  assert.match(prompt, /VOICE_33: Rule 33/);
  assert.match(prompt, /No target answers are provided\./);
  assert.match(prompt, /Final instruction:\nCompute and output only the target's 33 lines\.$/);
  assert.doesNotMatch(prompt, /VOICE_01:: Rule 1/);
});


test("percent formatting is stable", () => {
  assert.equal(formatPercent(16 / 33), "48.5%");
  assert.equal(formatPercent(1), "100.0%");
});


test("sealed replay labels keep study sentence mode and accuracy visible", () => {
  assert.equal(
    replayOptionLabel({
      study: "extreme_1",
      sentence_id: "X05",
      prompt_mode: "direct_compute",
      score: { exact_payload_count: 2 },
    }),
    "Extreme 1 · X05 · Direct compute · 2/33 exact",
  );
  assert.equal(
    replayOptionLabel({
      sentence_id: "T01",
      prompt_mode: "copy_control",
      score: { exact_payload_count: 31 },
    }),
    "Evolution 2 · T01 · Copy control · 31/33 exact",
  );
});
