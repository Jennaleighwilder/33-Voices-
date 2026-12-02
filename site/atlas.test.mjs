import test from 'node:test';
import assert from 'node:assert/strict';

import { matchesAtlasLabel, visibleAtlasLabels } from './atlas.mjs';

const labels = ['VOICE33', 'MIRROR_PROTOCOL', 'CLIO_HISTORY_MEMORY', 'SOLARPUNK'];

test('atlas label search is case-insensitive and treats spaces like separators', () => {
  assert.equal(matchesAtlasLabel('MIRROR_PROTOCOL', 'mirror protocol'), true);
  assert.equal(matchesAtlasLabel('CLIO_HISTORY_MEMORY', 'history'), true);
  assert.equal(matchesAtlasLabel('VOICE33', 'solar'), false);
});

test('atlas visible count follows the same matcher', () => {
  assert.equal(visibleAtlasLabels(labels, ''), 4);
  assert.equal(visibleAtlasLabels(labels, 'memory'), 1);
  assert.equal(visibleAtlasLabels(labels, 'protocol'), 1);
});
