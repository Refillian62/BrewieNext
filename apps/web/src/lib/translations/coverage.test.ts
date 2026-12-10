// Every literal text passed to $t(...) / translate(...) in the app must have a
// Dutch entry, so nothing is accidentally left English in the Dutch UI.
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { nl } from './nl';

const SRC = join(__dirname, '..', '..');

function sourceFiles(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return name === 'translations' ? [] : sourceFiles(path);
    return /\.(svelte|ts)$/.test(name) && !/\.test\.ts$/.test(name) ? [path] : [];
  });
}

function literalKeys(): Map<string, string> {
  const keys = new Map<string, string>();
  const pattern = /(?:\$t\(|\btr\(|\btranslate\(\s*\w+\s*,)\s*(['"`])((?:\\.|(?!\1).)*)\1/g;
  for (const file of sourceFiles(SRC)) {
    const source = readFileSync(file, 'utf8');
    for (const match of source.matchAll(pattern)) {
      if (match[1] === '`' && match[2].includes('${')) continue;
      keys.set(match[2].replace(/\\(['"`\\])/g, '$1'), file.replace(SRC, 'src'));
    }
  }
  return keys;
}

describe('Dutch app texts', () => {
  const keys = literalKeys();

  it('finds the translated texts in the source', () => {
    expect(keys.size).toBeGreaterThan(150);
  });

  it('has a Dutch entry for every text', () => {
    const missing = [...keys].filter(([key]) => !(key in nl)).map(([key, file]) => `${file}: ${key}`);
    expect(missing).toEqual([]);
  });

  it('has a Dutch entry for texts that are only chosen at run time', () => {
    const dynamic = [
      // session.status.toUpperCase(), runtime mode, primary screen control
      'IDLE', 'RUNNING', 'WAITING_FOR_INPUT', 'PAUSED', 'ERROR', 'COMPLETE', 'ABORTED', 'INTERRUPTED',
      'SIMULATION', 'HARDWARE', 'START', 'PAUSE', 'RESUME', 'RESTART',
      // program categories, busy overlay, recipe sources, initial notice
      'BREWING', 'CLEANING', 'MAINTENANCE', 'DIAGNOSTICS', 'Brewing', 'Cleaning', 'Maintenance', 'Diagnostics',
      'STARTING BREW…', 'RETRYING PROCEDURE…', 'SKIPPING PROCEDURE…',
      'bundled', 'user', 'Select a machine program to inspect or edit.',
      // backend pairing messages shown in the pairing dialog
      'Wrong pairing code', 'Too many wrong codes; start pairing again',
      'No active pairing request; start pairing again', 'A pairing request was just started; wait a few seconds',
      'Browser on {host}'
    ];
    expect(dynamic.filter((key) => !(key in nl))).toEqual([]);
  });

  it('keeps every {placeholder} in the Dutch text', () => {
    const broken = Object.entries(nl).filter(([en, dutch]) => {
      const names = (text: string) => [...text.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort().join(',');
      return names(en) !== names(dutch);
    }).map(([en]) => en);
    expect(broken).toEqual([]);
  });
});
