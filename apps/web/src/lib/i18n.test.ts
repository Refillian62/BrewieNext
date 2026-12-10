import { get } from 'svelte/store';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

async function fresh() {
  vi.resetModules();
  return import('./i18n');
}

beforeEach(() => window.localStorage.clear());
afterEach(() => vi.unstubAllGlobals());

describe('translate', () => {
  it('returns the Dutch text when one exists', async () => {
    const { translate } = await fresh();
    expect(translate('nl', 'Programs')).toBe('Programma’s');
  });

  it('falls back to the English text when no Dutch text exists', async () => {
    const { translate } = await fresh();
    expect(translate('nl', 'Something nobody translated')).toBe('Something nobody translated');
  });

  it('leaves English as it is', async () => {
    const { translate } = await fresh();
    expect(translate('en', 'Programs')).toBe('Programs');
  });

  it('fills in placeholders in both languages', async () => {
    const { translate } = await fresh();
    expect(translate('en', 'Runner command failed: {error}', { error: 'boom' })).toBe('Runner command failed: boom');
    expect(translate('nl', 'Runner command failed: {error}', { error: 'boom' })).toBe('Opdracht aan de uitvoering mislukt: boom');
  });

  it('shows an empty value for a missing parameter value', async () => {
    const { translate } = await fresh();
    expect(translate('en', 'Runner moved to {procedure}.', { procedure: undefined })).toBe('Runner moved to .');
  });

  it('keeps an unknown placeholder visible', async () => {
    const { translate } = await fresh();
    expect(translate('en', 'Hello {who}')).toBe('Hello {who}');
  });
});

describe('program texts', () => {
  it('translates a known program text and ignores surrounding spaces', async () => {
    const { translateProgram } = await fresh();
    expect(translateProgram('nl', ' Mash temperature ')).toBe('Maischtemperatuur');
  });

  it('falls back to the original program text', async () => {
    const { translateProgram } = await fresh();
    expect(translateProgram('nl', 'A brand-new maintainer step')).toBe('A brand-new maintainer step');
    expect(translateProgram('en', 'Mash temperature')).toBe('Mash temperature');
  });

  it('matches program texts regardless of letter case', async () => {
    const { translateProgram } = await fresh();
    expect(translateProgram('nl', 'Prepare Brew')).toBe('Brouwsel voorbereiden');
    expect(translateProgram('nl', 'prepare brew')).toBe('Brouwsel voorbereiden');
  });

  it('also knows app texts shown on the Brewie screen', async () => {
    const { translateProgram } = await fresh();
    expect(translateProgram('nl', 'Programs')).toBe('Programma’s');
  });

  it('passes empty and missing values through', async () => {
    const { translateProgram } = await fresh();
    expect(translateProgram('nl', '')).toBe('');
    expect(translateProgram('nl', undefined)).toBe('');
  });
});

describe('language choice', () => {
  it('starts in Dutch for a Dutch browser without a saved choice', async () => {
    vi.stubGlobal('navigator', { language: 'nl-NL' });
    const { language } = await fresh();
    expect(get(language)).toBe('nl');
  });

  it('starts in English for other browsers', async () => {
    vi.stubGlobal('navigator', { language: 'de-DE' });
    const { language } = await fresh();
    expect(get(language)).toBe('en');
  });

  it('remembers the choice and the t store follows it', async () => {
    const { setLanguage, t } = await fresh();
    setLanguage('nl');
    expect(window.localStorage.getItem('brewie-language')).toBe('nl');
    expect(get(t)('Programs')).toBe('Programma’s');
    setLanguage('en');
    expect(get(t)('Programs')).toBe('Programs');
  });

  it('restores a saved choice and ignores invalid ones', async () => {
    window.localStorage.setItem('brewie-language', 'nl');
    expect(get((await fresh()).language)).toBe('nl');
    window.localStorage.setItem('brewie-language', 'fr');
    vi.stubGlobal('navigator', { language: 'en-GB' });
    expect(get((await fresh()).language)).toBe('en');
  });

  it('ignores invalid values passed to setLanguage', async () => {
    const { setLanguage, language } = await fresh();
    setLanguage('nl');
    setLanguage('fr' as never);
    expect(get(language)).toBe('nl');
  });
});
