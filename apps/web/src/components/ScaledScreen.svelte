<script lang="ts">
  import { t } from '../lib/i18n';
  // Wraps a touchscreen replica (272×480) and scales it to the space it
  // gets in the browser studio. The ⤢ button enlarges the same instance into
  // a window-filling overlay, so the replica keeps its state.
  import { onDestroy, onMount } from 'svelte';
  import { SCREEN_BASE_HEIGHT, SCREEN_BASE_WIDTH, computePreviewScale } from '../lib/previewLayout';

  export let label = 'Brewie screen';

  // Space kept free around the enlarged replica for the close button.
  const OVERLAY_MARGIN = 96;

  let host: HTMLDivElement;
  let hostWidth = 0;
  let expanded = false;
  let viewportWidth = 0;
  let viewportHeight = 0;
  let observer: ResizeObserver | null = null;

  onMount(() => {
    if (typeof ResizeObserver === 'undefined') return;
    observer = new ResizeObserver((entries) => {
      const width = entries[0]?.contentRect.width;
      if (typeof width === 'number') hostWidth = width;
    });
    observer.observe(host);
  });
  onDestroy(() => observer?.disconnect());

  $: inlineScale = hostWidth > 0 ? computePreviewScale(hostWidth) : 1;
  $: scale = expanded
    ? computePreviewScale(viewportWidth - OVERLAY_MARGIN, viewportHeight - OVERLAY_MARGIN)
    : inlineScale;
  // The column keeps the inline size while the replica is enlarged, so the
  // page behind the overlay does not jump.
  $: reservedHeight = Math.round(SCREEN_BASE_HEIGHT * inlineScale);

  function toggle() {
    expanded = !expanded;
  }

  function onKeydown(event: KeyboardEvent) {
    if (expanded && event.key === 'Escape') {
      expanded = false;
      event.stopPropagation();
    }
  }
</script>

<svelte:window bind:innerWidth={viewportWidth} bind:innerHeight={viewportHeight} on:keydown={onKeydown} />

<div class="scaled-screen" class:expanded bind:this={host} style:min-height={`${reservedHeight}px`}>
  <button
    class="scaled-screen-toggle"
    type="button"
    aria-label={expanded ? $t('Close {screen}', { screen: label }) : $t('Enlarge {screen}', { screen: label })}
    title={expanded ? $t('Close (Esc)') : $t('Enlarge')}
    on:click={toggle}
  >{expanded ? '✕' : '⤢'}</button>
  <div class="scaled-screen-stage" style:height={expanded ? null : `${reservedHeight}px`}>
    <div
      class="scaled-screen-inner"
      style:width={`${SCREEN_BASE_WIDTH}px`}
      style:height={`${SCREEN_BASE_HEIGHT}px`}
      style:transform={`scale(${scale})`}
    ><slot /></div>
  </div>
</div>
