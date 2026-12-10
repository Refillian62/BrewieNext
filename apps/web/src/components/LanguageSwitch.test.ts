import { fireEvent, render, screen, waitFor } from '@testing-library/svelte';
import { get } from 'svelte/store';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const api = vi.hoisted(() => ({
  saveLanguagePreference: vi.fn(),
  loadLanguagePreference: vi.fn()
}));
vi.mock('../lib/api', () => api);

import { language, setLanguage } from '../lib/i18n';
import LanguageSwitch from './LanguageSwitch.svelte';

beforeEach(() => {
  vi.clearAllMocks();
  setLanguage('en');
  api.saveLanguagePreference.mockResolvedValue(undefined);
});

describe('studio switch', () => {
  it('shows EN and NL with the current one pressed', () => {
    render(LanguageSwitch);
    expect(screen.getByRole('button', { name: 'English' }).getAttribute('aria-pressed')).toBe('true');
    expect(screen.getByRole('button', { name: 'Nederlands' }).getAttribute('aria-pressed')).toBe('false');
  });

  it('switches to Dutch, marks the page language and tells the Brewie', async () => {
    render(LanguageSwitch);
    await fireEvent.click(screen.getByRole('button', { name: 'Nederlands' }));
    expect(get(language)).toBe('nl');
    expect(document.documentElement.lang).toBe('nl');
    expect(api.saveLanguagePreference).toHaveBeenCalledWith('nl');
  });

  it('keeps working when the Brewie cannot store the choice', async () => {
    api.saveLanguagePreference.mockRejectedValue(new Error('offline'));
    render(LanguageSwitch);
    await fireEvent.click(screen.getByRole('button', { name: 'Nederlands' }));
    expect(get(language)).toBe('nl');
  });
});

describe('touchscreen follower', () => {
  it('renders no buttons and adopts the language stored on the Brewie', async () => {
    api.loadLanguagePreference.mockResolvedValue('nl');
    render(LanguageSwitch, { follow: true });
    expect(screen.queryByRole('button')).toBeNull();
    await waitFor(() => expect(get(language)).toBe('nl'));
  });

  it('ignores missing or invalid stored values', async () => {
    api.loadLanguagePreference.mockResolvedValue(null);
    render(LanguageSwitch, { follow: true });
    await waitFor(() => expect(api.loadLanguagePreference).toHaveBeenCalled());
    expect(get(language)).toBe('en');
  });
});
