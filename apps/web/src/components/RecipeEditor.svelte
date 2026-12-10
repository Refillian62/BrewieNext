<script lang="ts">
  import { t } from '../lib/i18n';
  import type { Fermentable, HopAddition, MashStep, Recipe, RecipeSummary } from '../lib/model';

  export let recipes: RecipeSummary[] = [];
  export let recipe: Recipe | null = null;
  export let onSelect: (id: string) => void;
  export let onChange: (recipe: Recipe) => void;
  export let onValidate: () => void;
  export let onSave: () => void;
  export let onUse: () => void;
  export let onNew: () => void;

  const numberValue = (event: Event) => Number((event.currentTarget as HTMLInputElement).value);
  const textValue = (event: Event) => (event.currentTarget as HTMLInputElement).value;

  $: activeHops = recipe
    ? recipe.boil.hop_additions
        .map((addition) => ({
          ...addition,
          releaseAfter: recipe!.boil.duration_min - addition.minutes_remaining
        }))
        .sort((left, right) => right.minutes_remaining - left.minutes_remaining)
    : [];
  $: initialUnhopped = recipe && activeHops.length
    ? recipe.boil.duration_min - Math.max(...activeHops.map((addition) => addition.minutes_remaining))
    : recipe?.boil.duration_min || 0;

  function changeRoot(field: 'id' | 'name' | 'style' | 'description' | 'batch_volume_L', value: string | number) {
    if (!recipe) return;
    onChange({ ...recipe, [field]: value });
  }

  function changeWater(field: 'mash_volume_L' | 'sparge_volume_L', value: number) {
    if (!recipe) return;
    onChange({ ...recipe, water: { ...recipe.water, [field]: value } });
  }

  function changeMashIn(value: number) {
    if (!recipe) return;
    onChange({ ...recipe, mash: { ...recipe.mash, mash_in_temperature_C: value } });
  }

  function changeFermentable(index: number, field: keyof Fermentable, value: string | number) {
    if (!recipe) return;
    const fermentables = recipe.fermentables.map((item, itemIndex) => itemIndex === index ? { ...item, [field]: value } : item);
    onChange({ ...recipe, fermentables });
  }

  function addFermentable() {
    if (!recipe) return;
    onChange({ ...recipe, fermentables: [...recipe.fermentables, { name: 'New grain', amount_kg: 1, bag: 1 }] });
  }

  function removeFermentable(index: number) {
    if (!recipe) return;
    onChange({ ...recipe, fermentables: recipe.fermentables.filter((_, itemIndex) => itemIndex !== index) });
  }

  function changeMashStep(index: number, field: keyof MashStep, value: string | number) {
    if (!recipe) return;
    const steps = recipe.mash.steps.map((step, stepIndex) => stepIndex === index ? { ...step, [field]: value } : step);
    onChange({ ...recipe, mash: { ...recipe.mash, steps } });
  }

  function changeBoil(field: 'duration_min' | 'target_temperature_C', value: number) {
    if (!recipe) return;
    onChange({ ...recipe, boil: { ...recipe.boil, [field]: value } });
  }

  function changeHop(index: number, field: keyof HopAddition, value: string | number) {
    if (!recipe) return;
    const hop_additions = recipe.boil.hop_additions.map((addition, additionIndex) => additionIndex === index
      ? { ...addition, [field]: value }
      : addition);
    onChange({ ...recipe, boil: { ...recipe.boil, hop_additions } });
  }

  function changeSparge(field: 'target_temperature_C' | 'cycle_count', value: number) {
    if (!recipe) return;
    const sparge = recipe.sparge || { target_temperature_C: 78, cycle_count: 5 };
    onChange({ ...recipe, sparge: { ...sparge, [field]: value } });
  }

  function changeCooling(value: number) {
    if (!recipe) return;
    onChange({ ...recipe, cooling: { ...recipe.cooling, target_temperature_C: value } });
  }

  function changeSedimentation(value: number) {
    if (!recipe) return;
    onChange({ ...recipe, sedimentation: { duration_min: value } });
  }
</script>

<section class="recipe-studio">
  <header class="recipe-toolbar">
    <div>
      <div class="eyebrow">{$t('RECIPE LIBRARY')}</div>
      <select aria-label={$t('Selected recipe')} value={recipe?.id || ''} on:change={(event) => onSelect((event.currentTarget as HTMLSelectElement).value)}>
        {#if recipe && !recipes.some((item) => item.id === recipe?.id)}
          <option value={recipe.id}>{recipe.name} · {$t('unsaved')}</option>
        {/if}
        {#each recipes as item}
          <option value={item.id}>{item.name} · {$t(item.source)}</option>
        {/each}
      </select>
    </div>
    <div class="recipe-actions">
      <button on:click={onNew}>{$t('+ New recipe')}</button>
      <button on:click={onValidate}>{$t('Validate')}</button>
      <button on:click={onSave}>{$t('Save recipe')}</button>
      <button class="primary" on:click={onUse}>{$t('Use for brew')}</button>
    </div>
  </header>

  {#if recipe}
    <div class="recipe-form">
      <section class="recipe-card recipe-overview">
        <div class="eyebrow">{$t('OVERVIEW')}</div>
        <label>{$t('Recipe ID')}<input value={recipe.id} on:change={(event) => changeRoot('id', textValue(event).trim())} /></label>
        <label>{$t('Name')}<input value={recipe.name} on:input={(event) => changeRoot('name', textValue(event))} /></label>
        <label>{$t('Style')}<input value={recipe.style || ''} on:input={(event) => changeRoot('style', textValue(event))} /></label>
        <label>{$t('Batch volume (L)')}<input type="number" min="0" step="0.1" value={recipe.batch_volume_L} on:input={(event) => changeRoot('batch_volume_L', numberValue(event))} /></label>
        <label>{$t('Description')}<textarea value={recipe.description || ''} on:input={(event) => changeRoot('description', (event.currentTarget as HTMLTextAreaElement).value)}></textarea></label>
      </section>

      <section class="recipe-card">
        <div class="eyebrow">{$t('WATER')}</div>
        <div class="recipe-grid two">
          <label>{$t('Mash water (L)')}<input type="number" min="0" step="0.1" value={recipe.water.mash_volume_L} on:input={(event) => changeWater('mash_volume_L', numberValue(event))} /></label>
          <label>{$t('Sparge water (L)')}<input type="number" min="0" step="0.1" value={recipe.water.sparge_volume_L} on:input={(event) => changeWater('sparge_volume_L', numberValue(event))} /></label>
        </div>
      </section>

      <section class="recipe-card wide">
        <div class="recipe-card-heading"><div class="eyebrow">{$t('FERMENTABLES / GRAIN LOADING')}</div><button on:click={addFermentable}>{$t('+ Grain')}</button></div>
        {#each recipe.fermentables as fermentable, index}
          <div class="recipe-row grain-row">
            <input aria-label={$t('Grain name')} value={fermentable.name} on:input={(event) => changeFermentable(index, 'name', textValue(event))} />
            <input aria-label={$t('Grain kilograms')} type="number" min="0" step="0.01" value={fermentable.amount_kg} on:input={(event) => changeFermentable(index, 'amount_kg', numberValue(event))} />
            <input aria-label={$t('Grain bag')} value={fermentable.bag || ''} on:input={(event) => changeFermentable(index, 'bag', textValue(event))} />
            <button aria-label={$t('Remove grain')} on:click={() => removeFermentable(index)}>×</button>
          </div>
        {/each}
      </section>

      <section class="recipe-card wide">
        <div class="recipe-card-heading"><div><div class="eyebrow">{$t('TWO-REST MASH SCHEDULE')}</div><p class="field-help">{$t('Modern malts use two editable temperature rests.')}</p></div></div>
        <label class="compact-field">{$t('Mash-in temperature (°C)')}<input type="number" step="0.1" value={recipe.mash.mash_in_temperature_C} on:input={(event) => changeMashIn(numberValue(event))} /></label>
        {#each recipe.mash.steps as step, index}
          <div class="recipe-row mash-row">
            <span class="row-number">{index + 1}</span>
            <input aria-label={$t('Mash step name')} value={step.name} on:input={(event) => changeMashStep(index, 'name', textValue(event))} />
            <input aria-label={$t('Mash step temperature')} type="number" step="0.1" value={step.target_temperature_C} on:input={(event) => changeMashStep(index, 'target_temperature_C', numberValue(event))} />
            <input aria-label={$t('Mash step duration')} type="number" min="0" step="1" value={step.duration_min} on:input={(event) => changeMashStep(index, 'duration_min', numberValue(event))} />
            <span></span>
          </div>
        {/each}
        <div class="recipe-row-labels mash-labels"><span></span><span>{$t('Step')}</span><span>°C</span><span>{$t('Minutes')}</span><span></span></div>
      </section>

      <section class="recipe-card wide">
        <div class="eyebrow">{$t('BOIL & HOP CAGES')}</div>
        <div class="recipe-grid two">
          <label>{$t('Boil duration (min)')}<input type="number" min="1" step="1" value={recipe.boil.duration_min} on:input={(event) => changeBoil('duration_min', numberValue(event))} /></label>
          <label>{$t('Boil target (°C)')}<input type="number" step="0.1" value={recipe.boil.target_temperature_C} on:input={(event) => changeBoil('target_temperature_C', numberValue(event))} /></label>
        </div>

        <div class="hop-timeline" aria-label={$t('Hop release timeline')}>
          <div class="timeline-track">
            {#each activeHops as hop}
              <span class="timeline-marker" style={`left:${recipe.boil.duration_min ? (hop.releaseAfter / recipe.boil.duration_min) * 100 : 0}%`} title={`${$t('Cage {cage}', { cage: hop.cage })}: ${hop.hop}`}>
                <b>{hop.cage}</b><small>{$t('{minutes}m left', { minutes: hop.minutes_remaining })}</small>
              </span>
            {/each}
          </div>
          <div class="timeline-axis"><span>{$t('Start')}</span><span>{$t('{minutes} min initially unhopped', { minutes: initialUnhopped })}</span><span>{$t('End · 0 remaining')}</span></div>
        </div>

        {#each recipe.boil.hop_additions as hop, index}
          <div class="recipe-row hop-row">
            <strong>{$t('Cage {cage}', { cage: hop.cage })}</strong>
            <input aria-label={$t('Hop name for cage {cage}', { cage: hop.cage })} placeholder={$t('Empty or hop variety')} value={hop.hop || ''} on:input={(event) => changeHop(index, 'hop', textValue(event))} />
            <input aria-label={$t('Hop grams for cage {cage}', { cage: hop.cage })} type="number" min="0" step="0.1" placeholder="g" value={hop.amount_g || 0} on:input={(event) => changeHop(index, 'amount_g', numberValue(event))} />
            <input aria-label={$t('Minutes remaining for cage {cage}', { cage: hop.cage })} type="number" min="0" step="1" placeholder={$t('min left')} value={hop.minutes_remaining} on:input={(event) => changeHop(index, 'minutes_remaining', numberValue(event))} />
            <span class="release-time">{$t('Always releases after {minutes} min', { minutes: recipe.boil.duration_min - hop.minutes_remaining })}</span>
          </div>
        {/each}
      </section>

      <section class="recipe-card">
        <div class="eyebrow">{$t('SPARGE')}</div>
        <label>{$t('Target temperature (°C)')}<input type="number" step="0.1" value={recipe.sparge?.target_temperature_C || 78} on:input={(event) => changeSparge('target_temperature_C', numberValue(event))} /></label>
        <label>{$t('Cycles')}<input type="number" min="1" max="10" step="1" value={recipe.sparge?.cycle_count || 5} on:input={(event) => changeSparge('cycle_count', numberValue(event))} /></label>
      </section>

      <section class="recipe-card">
        <div class="eyebrow">{$t('COOLING')}</div>
        <label>{$t('Target temperature (°C)')}<input type="number" step="0.1" value={recipe.cooling.target_temperature_C} on:input={(event) => changeCooling(numberValue(event))} /></label>
      </section>

      <section class="recipe-card">
        <div class="eyebrow">{$t('SEDIMENTATION')}</div>
        <label>{$t('Undisturbed rest (min)')}<input type="number" min="1" step="1" value={recipe.sedimentation.duration_min} on:input={(event) => changeSedimentation(numberValue(event))} /></label>
      </section>
    </div>
  {:else}
    <p class="muted">{$t('No recipe loaded. Start the backend and select a recipe.')}</p>
  {/if}
</section>
