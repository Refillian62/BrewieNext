// English/Dutch translations. The English text is the key, so the code stays
// readable and anything without a Dutch entry simply stays English.
import { derived, writable } from 'svelte/store';
import { nl } from './translations/nl';
import { programsNl } from './translations/programs.nl';

export type Language = 'en' | 'nl';
export type Params = Record<string, string | number | null | undefined>;

const STORAGE_KEY = 'brewie-language';

export function isLanguage(value: unknown): value is Language {
  return value === 'en' || value === 'nl';
}

function format(text: string, params?: Params): string {
  if (!params) return text;
  return text.replace(/\{(\w+)\}/g, (match, name: string) =>
    Object.prototype.hasOwnProperty.call(params, name) ? String(params[name] ?? '') : match);
}

/** Translate an app text; English (or a missing Dutch entry) returns the key. */
export function translate(lang: Language, text: string, params?: Params): string {
  const translated = lang === 'nl' && Object.prototype.hasOwnProperty.call(nl, text) ? nl[text] : text;
  return format(translated, params);
}

/** Translate a text that comes from a brewing program (procedure files). */
export function translateProgram(lang: Language, text: string | null | undefined): string {
  if (!text) return '';
  if (lang !== 'nl') return text;
  const key = text.trim();
  if (Object.prototype.hasOwnProperty.call(programsNl, key)) return programsNl[key];
  // Screens sometimes show a program name in Title Case ("Prepare Brew").
  const folded = programsByLowerCase.get(key.toLowerCase());
  if (folded !== undefined) return folded;
  // The Brewie screen also shows a few app texts (e.g. the idle screen).
  return Object.prototype.hasOwnProperty.call(nl, key) ? nl[key] : text;
}

const programsByLowerCase = new Map(Object.entries(programsNl).map(([english, dutch]) => [english.toLowerCase(), dutch]));

function initialLanguage(): Language {
  try {
    const stored = window.localStorage.getItem(STORAGE_KEY);
    if (isLanguage(stored)) return stored;
  } catch { /* storage unavailable */ }
  const browser = typeof navigator !== 'undefined' ? String(navigator.language || '') : '';
  return browser.toLowerCase().startsWith('nl') ? 'nl' : 'en';
}

export const language = writable<Language>(typeof window !== 'undefined' ? initialLanguage() : 'en');

export function setLanguage(lang: Language): void {
  if (!isLanguage(lang)) return;
  language.set(lang);
  try { window.localStorage.setItem(STORAGE_KEY, lang); } catch { /* keep for this visit */ }
}

/** `$t('Programs')` in components; re-renders when the language changes. */
export const t = derived(language, ($language) => (text: string, params?: Params) => translate($language, text, params));

/** `$pt(label)` for texts that come from the brewing programs. */
export const pt = derived(language, ($language) => (text: string | null | undefined) => translateProgram($language, text));
