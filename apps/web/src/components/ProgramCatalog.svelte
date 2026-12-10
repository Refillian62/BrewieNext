<script lang="ts">
  import { pt, t } from '../lib/i18n';
  import type { ProgramSummary } from '../lib/model';

  export let programs: ProgramSummary[] = [];
  export let onOpen: (program: ProgramSummary) => void | Promise<void>;

  let loadingProgram = '';

  async function open(program: ProgramSummary) {
    if (loadingProgram) return;
    loadingProgram = program.id;
    try {
      await onOpen(program);
    } finally {
      loadingProgram = '';
    }
  }

  const categoryLabels: Record<ProgramSummary['category'], string> = {
    brewing: 'Brewing',
    cleaning: 'Cleaning',
    maintenance: 'Maintenance',
    diagnostics: 'Diagnostics'
  };

  $: categories = [...new Set(programs.map((program) => program.category))];
</script>

<section class="program-catalog">
  <div class="program-catalog-heading">
    <div>
      <div class="eyebrow">{$t('MACHINE PROGRAMS')}</div>
      <h1>{$t('What would you like the Brewie to do?')}</h1>
      <p>{$t('Select a program to inspect its workflow and procedures.')}</p>
    </div>
  </div>

  {#each categories as category}
    <section class="program-category">
      <h2>{$t(categoryLabels[category])}</h2>
      <div class="program-grid">
        {#each programs.filter((program) => program.category === category) as program}
          <button
            class:program-available={program.status === 'available'}
            class="program-card"
            class:pressed={loadingProgram === program.id}
            disabled={Boolean(loadingProgram)}
            on:click={() => open(program)}
            aria-label={`${$pt(program.label)}, ${program.status === 'available' ? $t('available') : $t('in design')}`}
          >
            <span class:available={program.status === 'available'} class="program-status">
              {program.status === 'available' ? $t('AVAILABLE') : $t('IN DESIGN')}
            </span>
            <strong>{$pt(program.label)}</strong>
            <p>{$pt(program.description)}</p>
            <small>{loadingProgram === program.id ? $t('Opening workflow…') : program.status === 'available' ? $t('Open workflow →') : $t('Open draft workflow →')}</small>
          </button>
        {/each}
      </div>
    </section>
  {/each}
</section>
