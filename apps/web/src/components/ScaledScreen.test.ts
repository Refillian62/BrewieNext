import { fireEvent, render, screen } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import Harness from './test-fixtures/ScaledScreenHarness.svelte';

type Callback = (entries: { contentRect: { width: number; height: number } }[]) => void;
let observers: Callback[] = [];

function stubResizeObserver() {
  observers = [];
  vi.stubGlobal('ResizeObserver', class {
    constructor(callback: Callback) { observers.push(callback); }
    observe() {}
    disconnect() {}
  });
}

function reportWidth(width: number) {
  for (const callback of observers) callback([{ contentRect: { width, height: 0 } }]);
}

const inner = () => screen.getByTestId('replica').parentElement as HTMLElement;
const outer = () => inner().parentElement as HTMLElement;

afterEach(() => vi.unstubAllGlobals());

describe('ScaledScreen', () => {
  it('shows the slotted replica at normal size without ResizeObserver', () => {
    vi.stubGlobal('ResizeObserver', undefined);
    render(Harness);
    expect(screen.getByTestId('replica').textContent).toBe('replica');
    expect(inner().style.transform).toBe('scale(1)');
  });

  it('scales the replica to the available width and reserves its height', async () => {
    stubResizeObserver();
    render(Harness);
    reportWidth(564);
    await Promise.resolve();
    await new Promise((resolve) => setTimeout(resolve));
    expect(inner().style.transform).toBe('scale(2)');
    expect(outer().style.height).toBe('980px');
  });

  it('enlarges and closes with the buttons and Esc, keeping the same replica', async () => {
    stubResizeObserver();
    render(Harness);
    const replica = screen.getByTestId('replica');
    await fireEvent.click(screen.getByRole('button', { name: 'Enlarge Brewmaster status' }));
    const wrapper = screen.getByRole('button', { name: 'Close Brewmaster status' }).closest('.scaled-screen') as HTMLElement;
    expect(wrapper.classList.contains('expanded')).toBe(true);
    expect(screen.getByTestId('replica')).toBe(replica);

    await fireEvent.keyDown(window, { key: 'Escape' });
    expect(screen.queryByRole('button', { name: 'Close Brewmaster status' })).toBeNull();
    expect(screen.getByTestId('replica')).toBe(replica);
  });

  it('ignores Esc when not enlarged', async () => {
    stubResizeObserver();
    render(Harness);
    await fireEvent.keyDown(window, { key: 'Escape' });
    expect(screen.getByRole('button', { name: 'Enlarge Brewmaster status' })).toBeTruthy();
  });
});
