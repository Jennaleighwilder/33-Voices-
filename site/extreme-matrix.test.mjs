import test from 'node:test';
import assert from 'node:assert/strict';

import {
  EXTREME_MODE_ORDER,
  orderExtremeCells,
  percentLabel,
  summarizeExtremeCells,
  toneForCell,
} from './extreme-matrix.mjs';

test('Extreme matrix preserves the frozen prompt-mode order', () => {
  assert.deepEqual(EXTREME_MODE_ORDER, [
    'copy_control',
    'direct_compute',
    'label_scaffold',
    'one_shot_transfer',
  ]);
});

test('Extreme cells sort by numeric sentence and frozen prompt mode', () => {
  const cells = [
    { sentence_id: 'X10', prompt_mode: 'copy_control' },
    { sentence_id: 'X02', prompt_mode: 'one_shot_transfer' },
    { sentence_id: 'X02', prompt_mode: 'direct_compute' },
  ];
  assert.deepEqual(
    orderExtremeCells(cells).map((cell) => `${cell.sentence_id}/${cell.prompt_mode}`),
    ['X02/direct_compute', 'X02/one_shot_transfer', 'X10/copy_control'],
  );
});

test('Extreme matrix labels rates and non-reportable values without invention', () => {
  assert.equal(percentLabel(1), '100.0%');
  assert.equal(percentLabel(0.515151), '51.5%');
  assert.equal(percentLabel(0), '0.0%');
  assert.equal(percentLabel(null), '—');
});

test('Extreme matrix tones distinguish status before accuracy', () => {
  assert.equal(toneForCell({ status: 'blocked', exact_payload_rate: null }), 'blocked');
  assert.equal(toneForCell({ status: 'unstable', exact_payload_rate: null }), 'unstable');
  assert.equal(toneForCell({ status: 'repeatable', exact_payload_rate: 0.2 }), 'low');
  assert.equal(toneForCell({ status: 'repeatable', exact_payload_rate: 0.5 }), 'mid');
  assert.equal(toneForCell({ status: 'repeatable', exact_payload_rate: 0.9 }), 'high');
});

test('Extreme matrix summary counts all 48 condition cells by status', () => {
  const cells = [
    ...Array.from({ length: 44 }, () => ({ status: 'repeatable' })),
    ...Array.from({ length: 3 }, () => ({ status: 'unstable' })),
    { status: 'blocked' },
  ];
  assert.deepEqual(summarizeExtremeCells(cells), {
    total: 48,
    repeatable: 44,
    unstable: 3,
    blocked: 1,
  });
});
