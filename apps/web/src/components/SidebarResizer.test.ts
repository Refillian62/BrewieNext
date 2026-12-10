import { fireEvent, render, screen } from '@testing-library/svelte';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import SidebarResizer from './SidebarResizer.svelte';

function setWindowWidth(width: number) {
  Object.defineProperty(window, 'innerWidth', { configurable: true, writable: true, value: width });
}

beforeEach(() => {
  window.localStorage.clear();
  setWindowWidth(1600);
});
afterEach(() => window.localStorage.clear());

const handle = () => screen.getByRole('separator', { name: 'Resize side panel' });
const width = () => Number(handle().getAttribute('aria-valuenow'));

describe('SidebarResizer', () => {
  it('is an accessible vertical separator showing the current width', () => {
    render(SidebarResizer, { width: 340 });
    expect(handle().getAttribute('aria-orientation')).toBe('vertical');
    expect(width()).toBe(340);
  });

  it('widens the panel when dragged to the left and remembers it', async () => {
    render(SidebarResizer, { width: 340 });
    await fireEvent.pointerDown(handle(), { clientX: 1000, button: 0 });
    await fireEvent.pointerMove(window, { clientX: 900 });
    await fireEvent.pointerUp(window, { clientX: 900 });
    expect(width()).toBe(440);
    expect(window.localStorage.getItem('brewie-sidebar-width')).toBe('440');
  });

  it('changes 20 px per arrow key', async () => {
    render(SidebarResizer, { width: 400 });
    await fireEvent.keyDown(handle(), { key: 'ArrowLeft' });
    expect(width()).toBe(420);
    await fireEvent.keyDown(handle(), { key: 'ArrowRight' });
    await fireEvent.keyDown(handle(), { key: 'ArrowRight' });
    expect(width()).toBe(380);
  });

  it('resets to 340 px on double-click', async () => {
    render(SidebarResizer, { width: 700 });
    await fireEvent.dblClick(handle());
    expect(width()).toBe(340);
  });

  it('stays between 320 px and 65 % of the window', async () => {
    render(SidebarResizer, { width: 340 });
    await fireEvent.pointerDown(handle(), { clientX: 1000, button: 0 });
    await fireEvent.pointerMove(window, { clientX: 0 });
    expect(width()).toBe(1040);
    await fireEvent.pointerMove(window, { clientX: 1600 });
    expect(width()).toBe(320);
    await fireEvent.pointerUp(window, { clientX: 1600 });
  });

  it('shrinks a too-wide panel when the window gets smaller', async () => {
    render(SidebarResizer, { width: 1000 });
    setWindowWidth(800);
    await fireEvent(window, new Event('resize'));
    expect(width()).toBe(520);
  });
});
