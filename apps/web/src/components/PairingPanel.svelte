<script lang="ts">
  import { get } from 'svelte/store';
  import { language, t, translate } from '../lib/i18n';
  // Device pairing UI.
  // - Touchscreen (kiosk): shows the six-digit code when a browser asks to pair.
  // - Browser on the home network: lets the user pair, shows pairing state,
  //   and opens automatically when the backend answers "pairing_required".
  import { onDestroy, onMount } from 'svelte';
  import ConfirmDialog from './ConfirmDialog.svelte';
  import {
    cancelPairing,
    completePairing,
    forgetPairing,
    loadPairingStatus,
    loadPendingPairing,
    pairingRequired,
    startPairing,
    type PairingStatus,
    type PendingPairing
  } from '../lib/api';

  export let kiosk = false;

  // Touchscreen state
  let pending: PendingPairing | null = null;
  let dismissedRequest = '';

  // Browser state
  let status: PairingStatus | null = null;
  let open = false;
  let requestId = '';
  let code = '';
  const startLanguage = get(language);
  let label = typeof window !== 'undefined' ? translate(startLanguage, 'Browser on {host}', { host: window.location.hostname }) : 'Browser';
  let busy = false;
  let error = '';

  let timer: number | undefined;

  async function refreshKiosk() {
    try {
      pending = await loadPendingPairing();
    } catch {
      pending = null;
    }
  }

  async function refreshBrowser() {
    try {
      status = await loadPairingStatus();
    } catch {
      status = null;
    }
  }

  onMount(() => {
    if (kiosk) {
      refreshKiosk();
      timer = window.setInterval(refreshKiosk, 1000);
    } else {
      refreshBrowser();
    }
  });
  onDestroy(() => { if (timer !== undefined) window.clearInterval(timer); });

  const unsubscribe = pairingRequired.subscribe((required) => {
    if (required && !kiosk) {
      open = true;
      refreshBrowser();
    }
  });
  onDestroy(unsubscribe);

  async function closeKioskDialog(cancel: boolean) {
    if (!pending) return;
    dismissedRequest = pending.request_id;
    if (cancel) {
      try { await cancelPairing(); } catch { /* the request may already have expired */ }
    }
  }

  async function requestCode() {
    busy = true;
    error = '';
    try {
      requestId = await startPairing(label);
      code = '';
    } catch (err) {
      error = err instanceof Error ? err.message : String(err);
    } finally {
      busy = false;
    }
  }

  async function submitCode() {
    busy = true;
    error = '';
    try {
      await completePairing(requestId, code);
      requestId = '';
      open = false;
      await refreshBrowser();
    } catch (err) {
      error = err instanceof Error ? err.message : String(err);
      if (/start pairing again/i.test(error)) requestId = '';
    } finally {
      busy = false;
    }
  }

  async function forget() {
    busy = true;
    try { await forgetPairing(); } catch { /* token is removed locally regardless */ }
    busy = false;
    await refreshBrowser();
  }

  function close() {
    open = false;
    error = '';
    pairingRequired.set(false);
  }
</script>

{#if kiosk}
  {#if pending && pending.request_id !== dismissedRequest}
    <ConfirmDialog
      title={$t('Pair device')}
      message={$t('{device} wants to control this Brewie. Enter code {code} in that browser. Only do this for your own devices.', { device: pending.label, code: pending.code })}
      confirmLabel={$t('DONE')}
      onConfirm={() => closeKioskDialog(false)}
      onCancel={() => closeKioskDialog(true)}
    />
  {/if}
{:else if status && (status.required || status.paired)}
  <button class="pairing-badge" class:paired={status.paired} on:click={() => (open = true)}>
    {status.paired ? $t('Paired') : $t('Not paired · view only')}
  </button>

  {#if open}
    <div class="confirm-overlay" role="presentation">
      <div class="confirm-dialog pairing-dialog" role="dialog" aria-modal="true" aria-label={$t('Pair this browser')}>
        <h2>{status.paired ? $t('This browser is paired') : $t('Pair this browser')}</h2>
        {#if status.paired}
          <p>{$t('This browser may change procedures, recipes and settings on the Brewie.')}</p>
          <div>
            <button on:click={close}>{$t('CLOSE')}</button>
            <button class="danger" disabled={busy} on:click={forget}>{$t('FORGET')}</button>
          </div>
        {:else if !requestId}
          <p>{$t('To make changes from this browser, pair it once with the Brewie. A code will appear on the Brewie touchscreen.')}</p>
          <label>{$t('Name for this browser')}
            <input bind:value={label} maxlength="60" />
          </label>
          {#if error}<p class="pairing-error">{$t(error)}</p>{/if}
          <div>
            <button on:click={close}>{$t('CANCEL')}</button>
            <button class="primary" disabled={busy} on:click={requestCode}>{$t('SHOW CODE')}</button>
          </div>
        {:else}
          <p>{$t('Type the six-digit code shown on the Brewie touchscreen. It is valid for 2 minutes.')}</p>
          <input class="pairing-code" bind:value={code} inputmode="numeric" autocomplete="one-time-code" maxlength="6" placeholder="000000" aria-label={$t('Pairing code')} />
          {#if error}<p class="pairing-error">{$t(error)}</p>{/if}
          <div>
            <button on:click={() => { requestId = ''; error = ''; }}>{$t('BACK')}</button>
            <button class="primary" disabled={busy || code.trim().length !== 6} on:click={submitCode}>{$t('PAIR')}</button>
          </div>
        {/if}
      </div>
    </div>
  {/if}
{/if}

<style>
  .pairing-badge { position: fixed; z-index: 900; right: 1rem; bottom: 1rem; padding: .4rem .75rem; color: #f0d29b; border-color: #8a6b35; background: #2a2418; font-size: .72rem; }
  .pairing-badge.paired { color: #bdf2d3; border-color: #4f9f78; background: #173a2b; }
  .pairing-dialog label { display: grid; gap: .3rem; margin-top: .6rem; color: #8ca5b0; font-size: .75rem; text-align: left; }
  .pairing-dialog input { padding: .55rem; color: #e8f0f4; border: 1px solid #38515e; border-radius: 7px; background: #0e1a20; font: inherit; }
  .pairing-code { width: 100%; margin-top: .4rem; text-align: center; font-size: 1.6rem; letter-spacing: .4em; font-variant-numeric: tabular-nums; }
  .pairing-error { color: #f0a09b; font-size: .8rem; }
</style>
