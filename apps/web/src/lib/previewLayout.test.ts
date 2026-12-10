import { afterEach, describe, expect, it, vi } from 'vitest';
import {
  DEFAULT_SIDEBAR_WIDTH,
  MAX_SCALE,
  MIN_SCALE,
  clampSidebarWidth,
  computePreviewScale,
  loadSidebarWidth,
  saveSidebarWidth
} from './previewLayout';

describe('computePreviewScale', () => {
  it('is 1 when the replica fits exactly', () => expect(computePreviewScale(282)).toBe(1));
  it('never shrinks below the minimum', () => expect(computePreviewScale(141)).toBe(MIN_SCALE));
  it('never grows beyond the maximum', () => expect(computePreviewScale(10000)).toBe(MAX_SCALE));
  it('is limited by the available height when given', () => expect(computePreviewScale(564, 490)).toBe(1));
  it('falls back to 1 for unusable sizes', () => {
    expect(computePreviewScale(Number.NaN)).toBe(1);
    expect(computePreviewScale(0)).toBe(1);
  });
});

describe('clampSidebarWidth', () => {
  it('keeps at least 320 px', () => expect(clampSidebarWidth(200, 1600)).toBe(320));
  it('keeps at most 65 % of the window', () => expect(clampSidebarWidth(2000, 1600)).toBe(1040));
  it('keeps 320 px even when the window is very narrow', () => expect(clampSidebarWidth(500, 400)).toBe(320));
});

describe('stored sidebar width', () => {
  afterEach(() => window.localStorage.clear());

  it('defaults to 340 px', () => expect(loadSidebarWidth(1600)).toBe(DEFAULT_SIDEBAR_WIDTH));
  it('restores a saved width', () => {
    saveSidebarWidth(900);
    expect(loadSidebarWidth(1600)).toBe(900);
  });
  it('clamps a width saved on a larger screen', () => {
    window.localStorage.setItem('brewie-sidebar-width', '5000');
    expect(loadSidebarWidth(1600)).toBe(1040);
  });
  it('ignores garbage', () => {
    window.localStorage.setItem('brewie-sidebar-width', 'abc');
    expect(loadSidebarWidth(1600)).toBe(DEFAULT_SIDEBAR_WIDTH);
  });
  it('does not throw when storage is unavailable', () => {
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('denied'); });
    expect(() => saveSidebarWidth(500)).not.toThrow();
  });
});
