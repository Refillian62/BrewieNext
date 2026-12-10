<script lang="ts">
  // Test-only harness: ScaledScreen with a recognisable slotted element.
  import ScaledScreen from '../ScaledScreen.svelte';
</script>

<ScaledScreen label="Brewmaster status"><div data-testid="replica">replica</div></ScaledScreen>
