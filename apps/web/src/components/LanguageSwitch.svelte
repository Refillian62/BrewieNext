<script lang="ts">
  // EN | NL switch for the browser studio. With `follow`, renders nothing and
  // makes the Brewie touchscreen adopt the language chosen in the studio.
  import { onDestroy, onMount } from 'svelte';
  import { loadLanguagePreference, saveLanguagePreference } from '../lib/api';
  import { isLanguage, language, setLanguage, t, type Language } from '../lib/i18n';

  export let follow = false;

  const FOLLOW_INTERVAL_MS = 3000;
  let timer: number | undefined;

  const unsubscribe = language.subscribe((value) => {
    if (typeof document !== 'undefined') document.documentElement.lang = value;
  });
  onDestroy(unsubscribe);

  async function adoptStoredLanguage() {
    try {
      const stored = await loadLanguagePreference();
      if (isLanguage(stored)) setLanguage(stored);
    } catch { /* keep the current language */ }
  }

  onMount(() => {
    if (!follow) return;
    adoptStoredLanguage();
    timer = window.setInterval(adoptStoredLanguage, FOLLOW_INTERVAL_MS);
  });
  onDestroy(() => { if (timer !== undefined) window.clearInterval(timer); });

  async function choose(lang: Language) {
    setLanguage(lang);
    try { await saveLanguagePreference(lang); } catch { /* the choice still applies in this browser */ }
  }
</script>

{#if !follow}
  <div class="language-switch" role="group" aria-label={$t('Language')}>
    <button type="button" aria-label="English" aria-pressed={$language === 'en'} class:active={$language === 'en'} on:click={() => choose('en')}>EN</button>
    <button type="button" aria-label="Nederlands" aria-pressed={$language === 'nl'} class:active={$language === 'nl'} on:click={() => choose('nl')}>NL</button>
  </div>
{/if}

<style>
  .language-switch { display: inline-flex; overflow: hidden; border: 1px solid #38515e; border-radius: 7px; }
  .language-switch button { padding: .45rem .6rem; border: 0; border-radius: 0; background: transparent; color: #8ca5b0; font-size: .72rem; font-weight: 800; letter-spacing: .06em; }
  .language-switch button + button { border-left: 1px solid #38515e; }
  .language-switch button.active { color: #071116; background: #65cde6; filter: none; }
</style>
