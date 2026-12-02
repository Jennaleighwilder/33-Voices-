import { computeVoices, validateSentence } from "./voices-engine.mjs";
import { scoreResponse } from "./response-scorer.mjs";


const MODE_NAMES = {
  copy_control: "Copy control",
  direct_compute: "Direct compute",
  label_scaffold: "Label scaffold",
  one_shot_transfer: "One-shot transfer",
};


export function formatPercent(value) {
  return `${(value * 100).toFixed(1)}%`;
}


export function replayOptionLabel(replay) {
  const study = replay.study === "extreme_1" ? "Extreme 1" : "Evolution 2";
  const mode = MODE_NAMES[replay.prompt_mode] ?? replay.prompt_mode;
  return `${study} · ${replay.sentence_id} · ${mode} · ${replay.score.exact_payload_count}/33 exact`;
}


export function buildDirectComputePrompt(sentence, rules) {
  if (!Array.isArray(rules) || rules.length !== 33) {
    throw new TypeError("The prompt requires exactly 33 rules.");
  }
  const ruleLines = rules.map(({ label, instruction }) => (
    `VOICE_${String(label).padStart(2, "0")}: ${instruction}`
  ));
  return [
    "Produce exactly 33 lines.",
    "Each line must use the form VOICE_XX:: payload.",
    "Output VOICE_01 through VOICE_33 once each, in order.",
    "Do not add commentary, markdown, blank lines, notes, or explanations.",
    "",
    "Target sentence:",
    `CUSTOM: ${sentence}`,
    "",
    "Rule catalog: voices-lab.rules.v2",
    "Rules:",
    ...ruleLines,
    "",
    "No target answers are provided.",
    "",
    "Final instruction:",
    "Compute and output only the target's 33 lines.",
  ].join("\n");
}


function byId(id) {
  const element = document.getElementById(id);
  if (!element) throw new Error(`Missing live-lab element: ${id}`);
  return element;
}


function make(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}


function voiceLabel(number) {
  return `VOICE_${String(number).padStart(2, "0")}`;
}


function renderLines(container, lines, statuses = []) {
  container.replaceChildren();
  const list = make("ol", "voice-list");
  lines.forEach((line, index) => {
    const status = statuses[index] ?? "computed";
    const item = make("li", `voice-line voice-${status}`);
    const badge = make("span", "line-status", status);
    badge.setAttribute("aria-label", `Line ${index + 1}: ${status}`);
    const code = make("code", "voice-code", line || `${voiceLabel(index + 1)}:: [missing]`);
    item.append(badge, code);
    list.append(item);
  });
  container.append(list);
}


function renderReplay(replay) {
  const scored = scoreResponse(replay.response, replay.expected_lines);
  const study = replay.study === "extreme_1" ? "Extreme 1" : "Evolution 2";
  byId("replay-kicker").textContent = `${replay.display_model} · ${study} ${replay.sentence_id} · ${MODE_NAMES[replay.prompt_mode] ?? replay.prompt_mode}`;
  byId("replay-score").textContent = `${scored.exactPayloadCount}/33 exact`;
  byId("replay-score-detail").textContent = [
    `${formatPercent(scored.exactPayloadRate)} payload accuracy`,
    `${scored.labelRecallCount}/33 labels`,
    scored.structuralCompliance ? "structure passed" : "structure failed",
  ].join(" · ");
  byId("replay-run-id").textContent = replay.run_id;
  byId("replay-receipt").textContent = replay.receipt_sha256;
  const statuses = scored.lines.map((line) => line.status);
  renderLines(byId("replay-output"), replay.response.split("\n"), statuses);
}


function renderPasteScore(score) {
  byId("paste-score").textContent = `${score.exactPayloadCount}/33 exact`;
  byId("paste-score-detail").textContent = [
    `${score.labelRecallCount}/33 labels`,
    `${score.lineCount} lines`,
    score.structuralCompliance ? "structure passed" : "structure failed",
    score.stopCompliance ? "stopped at 33" : "stop failed",
  ].join(" · ");
  renderLines(
    byId("paste-lines"),
    score.lines.map((line) => line.raw),
    score.lines.map((line) => line.status),
  );
}


async function loadData() {
  const response = await fetch("site/demo-data.json", { cache: "no-store" });
  if (!response.ok) throw new Error(`Demo evidence failed to load (${response.status}).`);
  return response.json();
}


async function initialize() {
  const data = await loadData();
  const replaySelect = byId("replay-mode");
  data.replays.forEach((replay, index) => {
    const option = make("option", "", replayOptionLabel(replay));
    option.value = String(index);
    replaySelect.append(option);
  });
  replaySelect.addEventListener("change", () => renderReplay(data.replays[Number(replaySelect.value)]));
  renderReplay(data.replays[0]);

  const presetSelect = byId("preset-select");
  data.presets.forEach((preset) => {
    const option = make("option", "", `${preset.sentence_id} · ${preset.category.replaceAll("_", " ")}`);
    option.value = preset.sentence_id;
    option.dataset.sentence = preset.text;
    presetSelect.append(option);
  });
  presetSelect.addEventListener("change", () => {
    const selected = presetSelect.selectedOptions[0];
    if (selected?.dataset.sentence) byId("sentence-input").value = selected.dataset.sentence;
  });

  let expectedLines = [];
  let currentPrompt = "";
  byId("compute-voices").addEventListener("click", async () => {
    const sentence = byId("sentence-input").value;
    const validation = validateSentence(sentence);
    const status = byId("sentence-status");
    if (!validation.valid) {
      status.textContent = validation.errors.join(" ");
      status.className = "form-status form-error";
      return;
    }
    status.textContent = `Valid · ${validation.byteLength} bytes · repeated word: ${validation.repeatedWord}`;
    status.className = "form-status form-valid";
    byId("compute-voices").disabled = true;
    try {
      expectedLines = await computeVoices(sentence);
      currentPrompt = buildDirectComputePrompt(sentence, data.rules);
      byId("prompt-output").textContent = currentPrompt;
      renderLines(byId("computed-output"), expectedLines);
      byId("computed-score").textContent = "33/33 deterministic lines";
      byId("model-response").disabled = false;
      byId("score-response").disabled = false;
      byId("copy-prompt").disabled = false;
      byId("custom-results").hidden = false;
    } finally {
      byId("compute-voices").disabled = false;
    }
  });

  byId("copy-prompt").addEventListener("click", async () => {
    await navigator.clipboard.writeText(currentPrompt);
    byId("copy-status").textContent = "Prompt copied.";
  });

  byId("score-response").addEventListener("click", () => {
    renderPasteScore(scoreResponse(byId("model-response").value, expectedLines));
    byId("paste-results").hidden = false;
  });

  byId("lab-load-status").textContent = `Evidence loaded · ${data.replays.length} sealed replays · rules ${data.rules_sha256.slice(0, 12)}…`;
}


if (typeof document !== "undefined") {
  initialize().catch((error) => {
    const status = document.getElementById("lab-load-status");
    if (status) status.textContent = `Lab unavailable: ${error.message}`;
  });
}
