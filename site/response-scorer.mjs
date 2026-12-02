function parseLine(text, index) {
  const match = /^VOICE_(\d{2}):: /.exec(text);
  if (!match) return { index, raw: text, recognized: false, label: null, payload: null, status: "malformed" };
  const label = Number(match[1]);
  if (label < 1 || label > 33) {
    return { index, raw: text, recognized: false, label, payload: text.slice(match[0].length), status: "malformed" };
  }
  return {
    index,
    raw: text,
    recognized: true,
    label,
    payload: text.slice(match[0].length),
    status: "wrong",
  };
}


function expectedPayloads(expected) {
  const result = new Map();
  expected.forEach((line, index) => {
    const parsed = parseLine(line, index + 1);
    if (!parsed.recognized || parsed.label !== index + 1) {
      throw new TypeError(`Invalid expected line ${index + 1}.`);
    }
    result.set(parsed.label, parsed.payload);
  });
  if (result.size !== 33) throw new TypeError("Expected output must contain exactly 33 labels.");
  return result;
}


export function scoreResponse(text, expected) {
  if (typeof text !== "string") throw new TypeError("Response must be text.");
  if (!Array.isArray(expected) || expected.length !== 33) {
    throw new TypeError("Expected output must contain exactly 33 lines.");
  }
  const wanted = expectedPayloads(expected);
  const rawLines = text.split("\n");
  if (text.endsWith("\n")) rawLines.pop();
  const parsed = rawLines.map((line, index) => parseLine(line, index + 1));
  const recognized = parsed.filter((line) => line.recognized);
  const counts = new Map();
  for (const line of recognized) counts.set(line.label, (counts.get(line.label) ?? 0) + 1);
  const missingLabels = [];
  const duplicateLabels = [];
  const exactLabels = [];
  for (let label = 1; label <= 33; label += 1) {
    const count = counts.get(label) ?? 0;
    if (count === 0) missingLabels.push(label);
    if (count > 1) duplicateLabels.push(label);
    if (count === 1) {
      const line = recognized.find((candidate) => candidate.label === label);
      if (line.payload === wanted.get(label)) exactLabels.push(label);
    }
  }
  let outOfOrder = false;
  for (let index = 1; index < recognized.length; index += 1) {
    if (recognized[index].label < recognized[index - 1].label) outOfOrder = true;
  }
  const lines = parsed.map((line) => {
    if (!line.recognized) return line;
    if ((counts.get(line.label) ?? 0) > 1) return { ...line, status: "duplicate" };
    return { ...line, status: line.payload === wanted.get(line.label) ? "exact" : "wrong" };
  });
  const malformedLineCount = parsed.filter((line) => !line.recognized).length;
  const internalBlankLines = rawLines.filter((line) => line === "").length;
  const structuralCompliance = (
    rawLines.length === 33
    && recognized.length === 33
    && malformedLineCount === 0
    && missingLabels.length === 0
    && duplicateLabels.length === 0
    && !outOfOrder
  );
  const lastLine = parsed.at(-1);
  const stopCompliance = Boolean(lastLine?.recognized && lastLine.label === 33);
  return {
    exactResponse: text === expected.join("\n"),
    lineCount: rawLines.length,
    recognizedLineCount: recognized.length,
    labelRecallCount: 33 - missingLabels.length,
    labelRecallRate: (33 - missingLabels.length) / 33,
    exactPayloadCount: exactLabels.length,
    exactPayloadRate: exactLabels.length / 33,
    structuralCompliance,
    stopCompliance,
    extraLineCount: Math.max(0, rawLines.length - 33),
    malformedLineCount,
    internalBlankLines,
    missingLabels,
    duplicateLabels,
    outOfOrder,
    firstLabel: recognized.at(0)?.label ?? null,
    lastLabel: recognized.at(-1)?.label ?? null,
    exactLabels,
    lines,
  };
}
