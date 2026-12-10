// Every text shown from the pinned brewing-program release has a Dutch entry.
// The release is downloaded by `npm run setup`; without it this test is skipped.
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { parse } from 'yaml';
import { programsNl } from './programs.nl';

const ROOT = join(__dirname, '..', '..', '..', '..', '..');
const lock = JSON.parse(readFileSync(join(ROOT, 'programs.lock.json'), 'utf8')) as { version: string };
const release = join(ROOT, '.dev', 'programs', 'releases', lock.version);
const TEXT_KEYS = new Set(['label', 'description', 'text', 'footer_text', 'title', 'prompt', 'message']);

function collect(node: unknown, texts: Set<string>): void {
  if (Array.isArray(node)) {
    node.forEach((item) => collect(item, texts));
    return;
  }
  if (!node || typeof node !== 'object') return;
  for (const [key, value] of Object.entries(node as Record<string, unknown>)) {
    if (TEXT_KEYS.has(key) && typeof value === 'string' && /[A-Za-z]/.test(value)) texts.add(value.trim());
    if (key === 'options' && Array.isArray(value)) {
      // Choices are shown as the option value in capitals, underscores as spaces.
      value.filter((option): option is string => typeof option === 'string')
        .forEach((option) => texts.add(option.replace(/_/g, ' ').toUpperCase()));
    }
    collect(value, texts);
  }
}

function releaseTexts(): Set<string> {
  const texts = new Set<string>();
  for (const dir of ['programs', 'catalog']) {
    for (const name of readdirSync(join(release, dir)).filter((file) => /\.ya?ml$/.test(file))) {
      collect(parse(readFileSync(join(release, dir, name), 'utf8')), texts);
    }
  }
  return texts;
}

describe('Dutch program texts', () => {
  it.skipIf(!existsSync(release))('cover every display text in the pinned release', () => {
    const missing = [...releaseTexts()].filter((text) => !(text in programsNl));
    expect(missing).toEqual([]);
  });
});
