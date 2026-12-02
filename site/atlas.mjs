export function normalizeAtlasText(value) {
  return String(value ?? '')
    .toLocaleLowerCase('en-US')
    .replace(/[_-]+/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

export function matchesAtlasLabel(label, query) {
  const normalizedQuery = normalizeAtlasText(query);
  if (!normalizedQuery) return true;
  const normalizedLabel = normalizeAtlasText(label);
  return normalizedQuery.split(' ').every((term) => normalizedLabel.includes(term));
}

export function visibleAtlasLabels(labels, query) {
  return labels.filter((label) => matchesAtlasLabel(label, query)).length;
}

export function mountAtlas(root = document) {
  const input = root.querySelector('#atlas-search');
  const count = root.querySelector('#atlas-count');
  const chips = [...root.querySelectorAll('[data-atlas-label]')];
  const families = [...root.querySelectorAll('[data-atlas-family]')];
  if (!input || !count || !chips.length) return;

  const update = () => {
    const query = input.value;
    let visible = 0;
    for (const chip of chips) {
      const matches = matchesAtlasLabel(chip.dataset.atlasLabel, query);
      chip.hidden = !matches;
      if (matches) visible += 1;
    }
    for (const family of families) {
      family.hidden = !family.querySelector('[data-atlas-label]:not([hidden])');
    }
    count.textContent = `${visible} of ${chips.length} labels`;
  };

  input.addEventListener('input', update);
  update();
}

if (typeof document !== 'undefined') {
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => mountAtlas());
  } else {
    mountAtlas();
  }
}
