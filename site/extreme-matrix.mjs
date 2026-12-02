export const EXTREME_MODE_ORDER = Object.freeze([
  'copy_control',
  'direct_compute',
  'label_scaffold',
  'one_shot_transfer',
]);

export const EXTREME_MODE_LABELS = Object.freeze({
  copy_control: 'Copy',
  direct_compute: 'Direct compute',
  label_scaffold: 'Label scaffold',
  one_shot_transfer: 'One-shot transfer',
});

function sentenceNumber(sentenceId) {
  const value = Number.parseInt(String(sentenceId).replace(/^X/, ''), 10);
  return Number.isFinite(value) ? value : Number.MAX_SAFE_INTEGER;
}

export function orderExtremeCells(cells) {
  return [...cells].sort((left, right) => {
    const sentenceDifference = sentenceNumber(left.sentence_id) - sentenceNumber(right.sentence_id);
    if (sentenceDifference) return sentenceDifference;
    return EXTREME_MODE_ORDER.indexOf(left.prompt_mode) - EXTREME_MODE_ORDER.indexOf(right.prompt_mode);
  });
}

export function percentLabel(value) {
  return typeof value === 'number' && Number.isFinite(value) ? `${(value * 100).toFixed(1)}%` : '—';
}

export function summarizeExtremeCells(cells) {
  const result = { total: cells.length, repeatable: 0, unstable: 0, blocked: 0 };
  for (const cell of cells) {
    if (cell.status in result && cell.status !== 'total') result[cell.status] += 1;
  }
  return result;
}

export function toneForCell(cell, metric = 'exact_payload_rate') {
  if (cell.status === 'blocked') return 'blocked';
  if (cell.status === 'unstable') return 'unstable';
  const rate = cell[metric];
  if (typeof rate !== 'number' || !Number.isFinite(rate)) return 'unreported';
  if (rate < 1 / 3) return 'low';
  if (rate < 2 / 3) return 'mid';
  return 'high';
}

function appendText(parent, tag, className, value) {
  const node = document.createElement(tag);
  node.className = className;
  node.textContent = value;
  parent.append(node);
  return node;
}

function renderMatrix(grid, cells, metric) {
  grid.replaceChildren();
  grid.setAttribute('role', 'table');
  grid.setAttribute('aria-label', `Extreme 1 ${metric.replaceAll('_', ' ')} by sentence and prompt mode`);

  const header = document.createElement('div');
  header.className = 'extreme-matrix-row extreme-matrix-head';
  header.setAttribute('role', 'row');
  appendText(header, 'span', 'extreme-axis', 'Sentence');
  for (const mode of EXTREME_MODE_ORDER) appendText(header, 'span', 'extreme-column-label', EXTREME_MODE_LABELS[mode]);
  grid.append(header);

  const ordered = orderExtremeCells(cells);
  const sentenceIds = [...new Set(ordered.map((cell) => cell.sentence_id))];
  for (const sentenceId of sentenceIds) {
    const row = document.createElement('div');
    row.className = 'extreme-matrix-row';
    row.setAttribute('role', 'row');
    appendText(row, 'strong', 'extreme-axis', sentenceId);
    for (const mode of EXTREME_MODE_ORDER) {
      const cell = ordered.find((item) => item.sentence_id === sentenceId && item.prompt_mode === mode);
      const node = document.createElement('div');
      node.className = 'extreme-cell';
      node.setAttribute('role', 'cell');
      if (!cell) {
        node.dataset.tone = 'missing';
        node.textContent = '—';
      } else {
        node.dataset.tone = toneForCell(cell, metric);
        appendText(node, 'strong', 'extreme-cell-rate', percentLabel(cell[metric]));
        appendText(node, 'span', 'extreme-cell-status', cell.status);
        node.title = `${sentenceId} · ${EXTREME_MODE_LABELS[mode]} · ${cell.status}`;
      }
      row.append(node);
    }
    grid.append(row);
  }
}

export async function mountExtremeMatrix(root = document, dataUrl = 'site/demo-data.json') {
  const grid = root.querySelector('#extreme-matrix-grid');
  const metric = root.querySelector('#extreme-metric');
  const status = root.querySelector('#extreme-matrix-status');
  if (!grid || !metric || !status) return;
  try {
    const response = await fetch(dataUrl, { cache: 'no-store' });
    if (!response.ok) throw new Error(`data request failed with ${response.status}`);
    const data = await response.json();
    const extreme = data.extreme_study;
    if (extreme?.status !== 'sealed' || !Array.isArray(extreme.cells) || extreme.cells.length !== 48) {
      throw new Error('sealed 48-cell Extreme publication is unavailable');
    }
    const summary = summarizeExtremeCells(extreme.cells);
    status.textContent = `${summary.total} sealed cells · ${summary.repeatable} repeatable · ${summary.unstable} unstable · ${summary.blocked} blocked`;
    const update = () => renderMatrix(grid, extreme.cells, metric.value);
    metric.addEventListener('change', update);
    update();
  } catch (error) {
    status.textContent = `Matrix unavailable: ${error instanceof Error ? error.message : String(error)}`;
  }
}

if (typeof document !== 'undefined') {
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => mountExtremeMatrix());
  } else {
    mountExtremeMatrix();
  }
}
