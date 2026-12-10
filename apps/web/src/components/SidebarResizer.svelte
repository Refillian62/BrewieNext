<script lang="ts">
  import { t } from '../lib/i18n';
  // Drag handle on the left edge of the browser studio's right column.
  // Dragging left widens the column; arrow keys change it in 20 px steps;
  // double-click resets it. The width is remembered in this browser.
  import { DEFAULT_SIDEBAR_WIDTH, clampSidebarWidth, saveSidebarWidth } from '../lib/previewLayout';

  export let width = DEFAULT_SIDEBAR_WIDTH;

  const KEY_STEP = 20;
  let dragStartX: number | null = null;
  let dragStartWidth = width;

  function setWidth(next: number, persist: boolean) {
    width = clampSidebarWidth(next, window.innerWidth);
    if (persist) saveSidebarWidth(width);
  }

  function onPointerDown(event: PointerEvent) {
    if (event.button !== 0) return;
    dragStartX = event.clientX;
    dragStartWidth = width;
    event.preventDefault();
  }

  function onPointerMove(event: PointerEvent) {
    if (dragStartX === null) return;
    setWidth(dragStartWidth + (dragStartX - event.clientX), false);
  }

  function onPointerUp() {
    if (dragStartX === null) return;
    dragStartX = null;
    saveSidebarWidth(width);
  }

  function onKeydown(event: KeyboardEvent) {
    if (event.key === 'ArrowLeft') setWidth(width + KEY_STEP, true);
    else if (event.key === 'ArrowRight') setWidth(width - KEY_STEP, true);
    else return;
    event.preventDefault();
  }

  function reset() {
    setWidth(DEFAULT_SIDEBAR_WIDTH, true);
  }
</script>

<svelte:window
  on:pointermove={onPointerMove}
  on:pointerup={onPointerUp}
  on:pointercancel={onPointerUp}
  on:resize={() => setWidth(width, false)}
/>

<!-- A focusable separator is an interactive ARIA widget; the linter treats every separator as static. -->
<!-- svelte-ignore a11y_no_noninteractive_tabindex a11y_no_noninteractive_element_interactions -->
<div
  class="sidebar-resizer"
  class:dragging={dragStartX !== null}
  role="separator"
  aria-label={$t('Resize side panel')}
  aria-orientation="vertical"
  aria-valuenow={width}
  aria-valuemin={320}
  tabindex="0"
  title={$t('Drag to resize · double-click to reset')}
  on:pointerdown={onPointerDown}
  on:keydown={onKeydown}
  on:dblclick={reset}
></div>
