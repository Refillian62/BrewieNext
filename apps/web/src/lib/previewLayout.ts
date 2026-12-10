// Layout maths for the touchscreen replicas in the browser studio's right
// column: how far a replica may be scaled, and how wide the column may be.

/** Replica size: 272×480 touchscreen plus a 5 px frame on each side. */
export const SCREEN_BASE_WIDTH = 282;
export const SCREEN_BASE_HEIGHT = 490;
export const MIN_SCALE = 0.75;
export const MAX_SCALE = 2.5;

export const DEFAULT_SIDEBAR_WIDTH = 340;
const MIN_SIDEBAR_WIDTH = 320;
const MAX_SIDEBAR_FRACTION = 0.65;
const STORAGE_KEY = 'brewie-sidebar-width';

/** Scale that fits a replica into the available space, within the limits. */
export function computePreviewScale(availableWidth: number, availableHeight?: number): number {
  if (!Number.isFinite(availableWidth) || availableWidth <= 0) return 1;
  let scale = availableWidth / SCREEN_BASE_WIDTH;
  if (availableHeight !== undefined && Number.isFinite(availableHeight) && availableHeight > 0) {
    scale = Math.min(scale, availableHeight / SCREEN_BASE_HEIGHT);
  }
  return Math.min(MAX_SCALE, Math.max(MIN_SCALE, scale));
}

/** Column width between 320 px and 65 % of the window; 320 px always wins. */
export function clampSidebarWidth(width: number, windowWidth: number): number {
  const maximum = Math.max(MIN_SIDEBAR_WIDTH, Math.floor(windowWidth * MAX_SIDEBAR_FRACTION));
  const value = Number.isFinite(width) ? width : DEFAULT_SIDEBAR_WIDTH;
  return Math.round(Math.min(maximum, Math.max(MIN_SIDEBAR_WIDTH, value)));
}

export function loadSidebarWidth(windowWidth: number): number {
  let stored: number = DEFAULT_SIDEBAR_WIDTH;
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    const parsed = raw === null ? Number.NaN : Number(raw);
    if (Number.isFinite(parsed)) stored = parsed;
  } catch { /* storage unavailable: use the default */ }
  return clampSidebarWidth(stored, windowWidth);
}

export function saveSidebarWidth(width: number): void {
  try {
    window.localStorage.setItem(STORAGE_KEY, String(Math.round(width)));
  } catch { /* storage unavailable: keep the width for this visit only */ }
}
