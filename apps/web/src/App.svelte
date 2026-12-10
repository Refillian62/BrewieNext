<script lang="ts">
  import { onMount } from 'svelte';
  import GraphCanvas from './components/GraphCanvas.svelte';
  import BrewieScreen from './components/BrewieScreen.svelte';
  import RecipeEditor from './components/RecipeEditor.svelte';
  import StateInspector from './components/StateInspector.svelte';
  import ProcedureStateGraph from './components/ProcedureStateGraph.svelte';
  import ProgramCatalog from './components/ProgramCatalog.svelte';
  import ProgramScreen from './components/ProgramScreen.svelte';
  import ConfirmDialog from './components/ConfirmDialog.svelte';
  import PairingPanel from './components/PairingPanel.svelte';
  import ScaledScreen from './components/ScaledScreen.svelte';
  import LanguageSwitch from './components/LanguageSwitch.svelte';
  import { get } from 'svelte/store';
  import { language, pt, t, translate, translateProgram, type Language, type Params } from './lib/i18n';
  import SidebarResizer from './components/SidebarResizer.svelte';
  import { DEFAULT_SIDEBAR_WIDTH, loadSidebarWidth } from './lib/previewLayout';
  import BusyOverlay from './components/BusyOverlay.svelte';
  import { addWorkflowStep, controlRuntime, createProcedure, loadGraph, loadMachineStatus, loadProcedure, loadPrograms, loadProgramsFromGitHub, loadProgramSyncStatus, loadRecipe, loadRecipes, loadRuntimeStatus, navigateRuntime, permitRuntimeControl, provideRuntimeInput, recoverRuntime, removeWorkflowStep, requestRuntimeControl, resolveGraph, saveProcedure, saveProgramsToGitHub, saveRecipe, sendMachineCommand, startRuntime, updateWorkflowStep, validateDraft, validateRecipe, type ProgramSyncStatus, type RuntimeStatus } from './lib/api';
  import { graph, session, selectedNode, selectedProcedure, editorMode, notice } from './lib/store';
  import { buildSimulationPlan, createIdleMachineStatus, type SimulationPlan } from './lib/simulation';
  import type { GraphNode, ProcedureDocument, ProgramSummary, Recipe, RecipeSummary } from './lib/model';

  let currentGraph = $graph;
  let currentSession = $session;
  let currentNode = $selectedNode;
  let currentProcedure = $selectedProcedure;
  let mode = $editorMode;
  let message = $notice;
  let selectedState = '';
  let programs: ProgramSummary[] = [];
  let recipes: RecipeSummary[] = [];
  let currentRecipe: Recipe | null = null;
  let procedureDirty = false;
  let nodeDirty = false;
  let recipeDirty = false;
  let simulationPlan: SimulationPlan | null = null;
  let runtimeSnapshot: RuntimeStatus | null = null;
  let machineStatus = createIdleMachineStatus();
  let simulationElapsed = 0;
  let simulationSpeed = 60;
  let simulationRunning = false;
  let runtimePolling = false;
  let appliedSessionId: string | null = null;
  let appliedRevision = -1;
  let controlRequestSent = false;
  let handledControlRequest = '';
  let kioskIdleRouteInitialized = false;
  let selectedProgramId = '';
  let dismissedTerminalSessionId: string | null = null;
  let busyMessage = '';
  // Translate texts set from script code (notice line, dialogs) in the current language.
  const tr = (text: string, params?: Params) => translate(get(language), text, params);
  let programSync: ProgramSyncStatus | null = null;
  let programSyncBusy = false;
  let dialog: { title: string; message: string; confirmLabel: string; danger: boolean; resolve: (value: boolean) => void } | null = null;
  const kioskMode = typeof window !== 'undefined' && window.location.search.indexOf('kiosk=1') !== -1;
  // Width of the browser studio's right column with the touchscreen replicas.
  let sidebarWidth = typeof window !== 'undefined' ? loadSidebarWidth(window.innerWidth) : DEFAULT_SIDEBAR_WIDTH;
  const requestedRuntimeView = typeof window !== 'undefined' && window.location.search.indexOf('view=runtime') !== -1;

  if (kioskMode && typeof document !== 'undefined') document.body.classList.add('kiosk-body');

  const unsubscribe = [
    graph.subscribe((value) => (currentGraph = value)),
    session.subscribe((value) => (currentSession = value)),
    selectedNode.subscribe((value) => (currentNode = value)),
    selectedProcedure.subscribe((value) => (currentProcedure = value)),
    editorMode.subscribe((value) => (mode = value)),
    notice.subscribe((value) => (message = value))
  ];

  onMount(() => {
    const warnBeforeUnload = (event: BeforeUnloadEvent) => {
      if (!procedureDirty && !nodeDirty && !recipeDirty) return;
      event.preventDefault();
      event.returnValue = '';
    };
    window.addEventListener('beforeunload', warnBeforeUnload);
    const refreshRuntime = async () => {
      if (runtimePolling) return;
      runtimePolling = true;
      try {
        const status = await loadRuntimeStatus();
        if (status.status === 'idle') {
          if (appliedSessionId !== null && activeRuntime(runtimeSnapshot)) return;
          appliedSessionId = null;
          appliedRevision = status.revision;
          runtimeSnapshot = status;
          machineStatus = status.machine;
          if (kioskMode && !kioskIdleRouteInitialized) {
            kioskIdleRouteInitialized = true;
            editorMode.set('runtime');
          }
          setIdleRuntimeScreen();
        } else if (terminalRuntime(status) && status.id === dismissedTerminalSessionId) {
          runtimeSnapshot = status;
          machineStatus = status.machine;
        } else {
          applyRuntimeSnapshot(status);
          editorMode.set('runtime');
          if (status.workflow && status.workflow !== currentGraph.name) {
            loadGraph(status.workflow).then((loaded) => graph.set(loaded)).catch(() => {});
          }
        }
        const pending = status.control.pending_request;
        if (kioskMode && pending && pending.id !== handledControlRequest) {
          handledControlRequest = pending.id;
          answerRemoteControl(true);
        }
      } catch (error) {
        message = tr('Runtime connection failed: {error}', { error: error instanceof Error ? error.message : String(error) });
      } finally {
        runtimePolling = false;
      }
    };
    refreshRuntime();
    const runtimeTimer = window.setInterval(refreshRuntime, 500);
    debug('App mounted; loading graph');
    loadGraph()
      .then((value) => {
        graph.set(value);
        debug(`Workflow loaded: ${value.nodes.length} procedures`);
      })
      .catch((error) => debug(`GRAPH ERROR: ${error instanceof Error ? error.message : String(error)}`));
    loadPrograms()
      .then((value) => (programs = value))
      .catch((error) => debug(`PROGRAM ERROR: ${error instanceof Error ? error.message : String(error)}`));
    loadProgramSyncStatus()
      .then((value) => (programSync = value))
      .catch(() => { /* older backends do not expose repository synchronization */ });
    const refreshProgramCatalog = async () => {
      try {
        programs = await loadPrograms(false);
        window.clearInterval(programTimer);
        debug(`Program catalog connected: ${programs.length} programs`);
      } catch (error) {
        debug(`PROGRAM RETRY: ${error instanceof Error ? error.message : String(error)}`);
      }
    };
    const programTimer = window.setInterval(refreshProgramCatalog, 2000);
    loadRecipes()
      .then(async (value) => {
        recipes = value;
        if (value.length) currentRecipe = await loadRecipe(value[0].id);
        if (requestedRuntimeView) {
          editorMode.set('runtime');
          await prepareSimulation();
        }
      })
      .catch((error) => debug(`RECIPE ERROR: ${error instanceof Error ? error.message : String(error)}`));
    return () => {
      window.removeEventListener('beforeunload', warnBeforeUnload);
      window.clearInterval(runtimeTimer);
      window.clearInterval(programTimer);
      unsubscribe.forEach((stop) => stop());
    };
  });

  function ask(title: string, text: string, confirmLabel = tr('CONFIRM'), danger = false): Promise<boolean> {
    return new Promise((resolve) => { dialog = { title: tr(title), message: tr(text), confirmLabel: tr(confirmLabel), danger, resolve }; });
  }

  function closeDialog(result: boolean) {
    const active = dialog;
    dialog = null;
    active?.resolve(result);
  }

  function programSyncLabel(lang: Language) {
    const branch = programSync?.branch || 'main';
    if (!programSync?.configured) return translate(lang, 'GITHUB NOT CONFIGURED');
    if (!programSync.initialized) return translate(lang, '{branch} · NOT LOADED', { branch });
    if (programSync.dirty || programSync.ahead) return translate(lang, '{branch} · LOCAL CHANGES', { branch });
    if (programSync.behind) return translate(lang, '{branch} · UPDATE AVAILABLE', { branch });
    return translate(lang, '{branch} · SAVED', { branch });
  }

  async function refreshProgramSync() {
    try { programSync = await loadProgramSyncStatus(); } catch { /* keep prior status */ }
  }

  async function loadFromGitHub() {
    if (!programSync?.configured || programSyncBusy) return;
    if (procedureDirty || nodeDirty) {
      message = tr('Save the open procedure or workflow changes before loading from GitHub.');
      return;
    }
    if (!programSync.load_allowed) {
      message = tr('GitHub Load is locked while a brew session is active.');
      return;
    }
    const confirmed = await ask(
      tr('Load procedures from GitHub?'),
      tr('Load the latest {branch} workflow set? Unsaved files in the repository will be protected.', { branch: programSync.branch || 'main' }),
      tr('LOAD')
    );
    if (!confirmed) return;
    programSyncBusy = true;
    message = tr('Loading and validating procedures from GitHub…');
    try {
      programSync = await loadProgramsFromGitHub();
      programs = await loadPrograms(false);
      const loadedGraph = await loadGraph(currentGraph.name);
      graph.set(loadedGraph);
      const activeNode = loadedGraph.nodes.find((node) => node.id === currentNode.id) || loadedGraph.nodes[0];
      if (activeNode) {
        selectedNode.set(activeNode);
        selectedProcedure.set(await loadProcedure(activeNode.procedure));
      }
      selectedState = '';
      message = tr('Loaded and validated {branch} at {head}.', { branch: programSync.branch || 'main', head: programSync.head || tr('latest commit') });
    } catch (error) {
      message = tr('GitHub Load failed: {error}', { error: error instanceof Error ? error.message : tr('unknown error') });
      await refreshProgramSync();
    } finally {
      programSyncBusy = false;
    }
  }

  async function saveToGitHub() {
    if (!programSync?.configured || programSyncBusy) return;
    if (procedureDirty || nodeDirty) {
      message = tr('Save the open procedure or workflow changes before saving to GitHub.');
      return;
    }
    programSyncBusy = true;
    message = tr('Validating and saving procedures to GitHub…');
    try {
      programSync = await saveProgramsToGitHub();
      message = programSync.changed
        ? tr('Committed and pushed procedures to GitHub {branch} at {head}. GitHub validation runs afterward.', { branch: programSync.branch || 'main', head: programSync.head })
        : tr('No new procedure changes; GitHub is already up to date.');
    } catch (error) {
      message = tr('GitHub Save failed: {error}', { error: error instanceof Error ? error.message : tr('unknown error') });
      await refreshProgramSync();
    } finally {
      programSyncBusy = false;
    }
  }

  function allowNavigation() {
    if (!procedureDirty && !nodeDirty && !recipeDirty) return true;
    if (!window.confirm('You have unsaved changes. Discard them and leave this page?')) return false;
    procedureDirty = false;
    nodeDirty = false;
    recipeDirty = false;
    return true;
  }

  async function selectNode(id: string) {
    if (!allowNavigation()) return;
    const node = currentGraph.nodes.find((candidate) => candidate.id === id);
    if (!node) return;
    selectedNode.set(node);
    selectedProcedure.set(await loadProcedure(node.procedure));
    selectedState = '';
    editorMode.set('procedure');
  }

  async function showRuntime() {
    if (mode !== 'runtime' && !allowNavigation()) return;
    const program = programs.find((candidate) => candidate.workflow === currentGraph.name);
    if (program?.status !== 'available') {
      message = tr('{program} is still in design and cannot run yet.', { program: program?.label || currentGraph.name });
      return;
    }
    editorMode.set('runtime');
    if (!simulationPlan) await prepareSimulation();
  }
  function showPrograms() {
    if (mode !== 'programs' && !allowNavigation()) return;
    if (terminalRuntime(runtimeSnapshot)) dismissedTerminalSessionId = runtimeSnapshot?.id || null;
    editorMode.set('programs');
  }
  function showOverview() { if (mode === 'overview' || allowNavigation()) editorMode.set('overview'); }
  function showRecipes() { if (mode === 'recipes' || allowNavigation()) editorMode.set('recipes'); }
  async function openProgram(program: ProgramSummary) {
    if (!allowNavigation()) return;
    if (!program.workflow) {
      message = tr('{program} does not have a workflow document yet.', { program: program.label });
      return;
    }
    try {
      const loadedGraph = await loadGraph(program.workflow);
      const firstNode = loadedGraph.nodes[0];
      const [loadedRecipe, loadedProcedure] = await Promise.all([
        loadedGraph.default_recipe ? loadRecipe(loadedGraph.default_recipe) : Promise.resolve(null),
        firstNode ? loadProcedure(firstNode.procedure) : Promise.resolve(null)
      ]);
      graph.set(loadedGraph);
      if (loadedRecipe) {
        currentRecipe = loadedRecipe;
        recipeDirty = false;
      }
      if (firstNode) {
        selectedNode.set(firstNode);
        selectedProcedure.set(loadedProcedure);
      } else {
        selectedProcedure.set(null);
      }
      selectedState = '';
      nodeDirty = false;
      simulationPlan = null;
      selectedProgramId = program.id;
      editorMode.set(kioskMode ? 'runtime' : 'overview');
      setIdleRuntimeScreen();
      message = program.status === 'available'
        ? kioskMode ? tr('{program} selected. Press START when the machine is ready.', { program: translateProgram(get(language), program.label) }) : tr('Opened {program}.', { program: translateProgram(get(language), program.label) })
        : tr('Opened {program} draft. Add its first procedure to begin designing it.', { program: translateProgram(get(language), program.label) });
    } catch (error) {
      message = tr('Program load failed: {error}', { error: error instanceof Error ? error.message : tr('unknown error') });
    }
  }
  async function selectRecipe(id: string) {
    if (currentRecipe?.id === id || !allowNavigation()) return;
    try {
      currentRecipe = await loadRecipe(id);
      recipeDirty = false;
      message = tr('Loaded recipe {recipe}.', { recipe: currentRecipe.name });
    } catch (error) {
      message = tr('Recipe load failed: {error}', { error: error instanceof Error ? error.message : tr('unknown error') });
    }
  }
  function editRecipe(recipe: Recipe) {
    currentRecipe = recipe;
    recipeDirty = true;
    message = tr('Recipe {recipe} has unsaved changes.', { recipe: recipe.name });
  }
  function newRecipe() {
    if (!allowNavigation()) return;
    let suffix = 1;
    let id = 'new_recipe';
    while (recipes.some((recipe) => recipe.id === id)) id = `new_recipe_${++suffix}`;
    currentRecipe = {
      schema_version: 1,
      id,
      name: 'New recipe',
      description: '',
      style: '',
      batch_volume_L: 20,
      water: { mash_volume_L: 15, sparge_volume_L: 10 },
      fermentables: [{ name: 'Pale malt', amount_kg: 4, bag: 1 }],
      mash: {
        mash_in_temperature_C: 63,
        steps: [
          { name: 'Saccharification', target_temperature_C: 67, duration_min: 60 },
          { name: 'Mash out', target_temperature_C: 76, duration_min: 10 }
        ]
      },
      sparge: { target_temperature_C: 78, cycle_count: 5 },
      boil: {
        duration_min: 60,
        target_temperature_C: 100,
        hop_additions: [60, 30, 10, 5].map((minutes_remaining, index) => ({
          cage: index + 1,
          hop: '',
          amount_g: 0,
          minutes_remaining
        }))
      },
      cooling: { target_temperature_C: 20 },
      sedimentation: { duration_min: 20 },
      yeasts: []
    };
    recipeDirty = true;
    message = tr('New recipe draft created. Change its ID and details before saving.');
  }
  async function validateCurrentRecipe() {
    if (!currentRecipe) return;
    try {
      const result = await validateRecipe(currentRecipe);
      message = result.valid ? tr('Recipe is valid.') : tr('Recipe has {count} validation error(s): {first}', { count: result.errors.length, first: result.errors[0] || '' });
    } catch (error) {
      message = tr('Recipe validation failed: {error}', { error: error instanceof Error ? error.message : tr('unknown error') });
    }
  }
  async function saveCurrentRecipe() {
    if (!currentRecipe) return;
    try {
      const result = await validateRecipe(currentRecipe);
      if (!result.valid) {
        message = tr('Recipe not saved: {reason}', { reason: result.errors[0] || tr('validation failed') });
        return;
      }
      await saveRecipe(currentRecipe);
      recipes = await loadRecipes();
      recipeDirty = false;
      message = tr('Saved recipe {recipe}.', { recipe: currentRecipe.name });
    } catch (error) {
      message = tr('Recipe save failed: {error}', { error: error instanceof Error ? error.message : tr('unknown error') });
    }
  }
  async function useCurrentRecipe() {
    if (!currentRecipe) return;
    try {
      const result = await validateRecipe(currentRecipe);
      if (!result.valid) {
        message = tr('Cannot use recipe: {reason}', { reason: result.errors[0] || tr('validation failed') });
        return;
      }
      await saveRecipe(currentRecipe);
      recipeDirty = false;
      const resolved = await resolveGraph(currentRecipe.id, currentGraph.name);
      graph.set(resolved);
      simulationPlan = null;
      runtimeSnapshot = null;
      editorMode.set('overview');
      message = tr('Brew workflow prepared with {recipe}.', { recipe: currentRecipe.name });
    } catch (error) {
      message = tr('Preparing brew failed: {error}', { error: error instanceof Error ? error.message : tr('unknown error') });
    }
  }
  function debug(message: string) {
    const panel = document.getElementById('boot-debug');
    if (panel && window.location.search.indexOf('debug=1') !== -1) panel.textContent += `\n${message}`;
  }
  function formatSimulationTime(seconds: number) {
    const total = Math.max(0, Math.round(seconds));
    const hours = Math.floor(total / 3600);
    const minutes = Math.floor((total % 3600) / 60);
    const secs = total % 60;
    return hours ? `${hours}:${String(minutes).padStart(2, '0')}:${String(secs).padStart(2, '0')}` : `${minutes}:${String(secs).padStart(2, '0')}`;
  }
  function simulationSegments() {
    if (!simulationPlan) return [];
    const segments: { key: string; label: string; start: number; end: number }[] = [];
    let cursor = 0;
    for (const step of simulationPlan.steps) {
      const key = step.nodeIds.join('+');
      const end = cursor + step.durationS;
      const previous = segments[segments.length - 1];
      if (previous?.key === key) previous.end = end;
      else {
        const label = step.nodeIds.map((id) => currentGraph.nodes.find((node) => node.id === id)?.label || id).join(' + ');
        segments.push({ key, label, start: cursor, end });
      }
      cursor = end;
    }
    return segments;
  }
  function applyRuntimeSnapshot(snapshot: RuntimeStatus) {
    if (snapshot.id === appliedSessionId && snapshot.revision < appliedRevision) return;
    appliedSessionId = snapshot.id;
    appliedRevision = snapshot.revision;
    runtimeSnapshot = snapshot;
    simulationElapsed = snapshot.elapsed_s;
    simulationSpeed = snapshot.speed;
    simulationRunning = snapshot.status === 'running';
    machineStatus = snapshot.machine;
    currentSession = {
      graph_id: snapshot.workflow || currentGraph.name,
      active_node: snapshot.active_nodes[0] || '',
      active_procedure: snapshot.active_procedure || '',
      active_state: snapshot.active_state || '',
      status: snapshot.status,
      screen: { ...snapshot.screen, status: snapshot.status }
    };
    session.set(currentSession);
  }

  function activeRuntime(snapshot: RuntimeStatus | null) {
    return Boolean(snapshot && ['running', 'waiting_for_input', 'paused'].includes(snapshot.status));
  }

  function terminalRuntime(snapshot: RuntimeStatus | null) {
    return Boolean(snapshot && ['complete', 'error', 'aborted'].includes(snapshot.status));
  }

  function setIdleRuntimeScreen() {
    const selectedProgram = programs.find((program) => program.id === selectedProgramId);
    currentSession = {
      graph_id: currentGraph.name,
      active_node: '',
      active_procedure: '',
      active_state: '',
      status: 'idle',
      screen: {
        title: selectedProgram ? tr('{program} ready', { program: translateProgram(get(language), selectedProgram.label) }) : tr('BrewieNext ready'),
        message: kioskMode
          ? selectedProgram
            ? tr('{program} is selected. Press START to begin hardware mode.', { program: translateProgram(get(language), selectedProgram.label) })
            : tr('Choose Programs to select a machine workflow, or use Machine status.')
          : tr('Select a recipe and start simulation or hardware mode.'),
        footer_message: '',
        status: 'idle',
        readouts: [],
        choices: [],
        progress: null,
        allowed_controls: ['start']
      }
    };
    session.set(currentSession);
  }

  async function prepareSimulation() {
    if (!currentRecipe) {
      message = tr('Load or select a recipe before starting the simulation.');
      return;
    }
    try {
      const names = [...new Set(currentGraph.nodes.map((node) => node.procedure))];
      const loaded = await Promise.all(names.map(async (name) => [name, await loadProcedure(name)] as const));
      const procedures = Object.fromEntries(loaded.filter((entry): entry is readonly [string, ProcedureDocument] => entry[1] !== null));
      simulationPlan = buildSimulationPlan(currentGraph, currentRecipe, procedures);
      const existing = await loadRuntimeStatus();
      if (existing.status !== 'idle') {
        applyRuntimeSnapshot(existing);
        message = tr('{mode} session restored.', { mode: existing.mode === 'hardware' ? tr('Hardware brew') : tr('Simulation') });
      } else {
        simulationElapsed = 0;
        simulationRunning = false;
        message = tr('Runner ready: estimated {time} at 1×, {fast} at 60×.', { time: formatSimulationTime(simulationPlan.totalSeconds), fast: formatSimulationTime(simulationPlan.totalSeconds / 60) });
      }
    } catch (error) {
      message = tr('Simulation setup failed: {error}', { error: error instanceof Error ? error.message : tr('unknown error') });
    }
  }
  async function startSimulation() {
    if (!currentRecipe) return;
    try {
      if (activeRuntime(runtimeSnapshot)) {
        if (runtimeSnapshot?.status === 'paused') applyRuntimeSnapshot(await controlRuntime('resume'));
        else if (runtimeSnapshot?.status === 'waiting_for_input') message = tr('The runner is waiting for the choice shown on the local screen.');
        return;
      }
      applyRuntimeSnapshot(await startRuntime({ mode: 'simulation', recipe_id: currentRecipe.id, workflow: currentGraph.name, speed: simulationSpeed }));
      message = tr('Authoritative simulation running at {speed}×.', { speed: simulationSpeed });
    } catch (error) {
      message = tr('Simulation start failed: {error}', { error: error instanceof Error ? error.message : String(error) });
    }
  }
  async function pauseSimulation() {
    try {
      applyRuntimeSnapshot(await controlRuntime('pause'));
      message = tr('Runner paused at {time}.', { time: formatSimulationTime(simulationElapsed) });
    } catch (error) {
      message = tr('Pause failed: {error}', { error: error instanceof Error ? error.message : String(error) });
    }
  }
  async function resetSimulation() {
    if (!currentRecipe) return;
    if (runtimeSnapshot?.mode === 'hardware' && !['complete', 'error', 'aborted'].includes(runtimeSnapshot.status)) {
      message = tr('Abort the hardware brew explicitly before starting a simulation.');
      return;
    }
    try {
      if (activeRuntime(runtimeSnapshot)) await controlRuntime('abort');
      applyRuntimeSnapshot(await startRuntime({ mode: 'simulation', recipe_id: currentRecipe.id, workflow: currentGraph.name, speed: simulationSpeed }));
      message = tr('Simulation restarted from the first procedure.');
    } catch (error) {
      message = tr('Simulation reset failed: {error}', { error: error instanceof Error ? error.message : String(error) });
    }
  }
  async function startHardwareRuntime() {
    if (busyMessage || !currentRecipe || !await ask(tr('Start real brew?'), tr('The runner will make the AVR safe with P999, initialize it, and then operate heaters, pumps, and valves.'), tr('START BREW'), true)) return;
    if (activeRuntime(runtimeSnapshot) && !await ask(tr('Replace active session?'), tr('The active runner must be aborted and all outputs closed before a new brew can start.'), tr('ABORT & REPLACE'), true)) return;
    busyMessage = 'STARTING BREW…';
    message = tr('Making the machine safe and initializing the AVR…');
    try {
      if (activeRuntime(runtimeSnapshot)) {
        await controlRuntime('abort');
      }
      applyRuntimeSnapshot(await startRuntime({ mode: 'hardware', recipe_id: currentRecipe.id, workflow: currentGraph.name, confirm_hardware: true }));
      message = tr('Hardware runner started at 1×; AVR commands are live.');
    } catch (error) {
      message = tr('Hardware start failed: {error}', { error: error instanceof Error ? error.message : String(error) });
    } finally {
      busyMessage = '';
    }
  }
  async function setRuntimeSpeed() {
    if (runtimeSnapshot?.mode !== 'simulation' || ['complete', 'error', 'aborted'].includes(runtimeSnapshot.status)) return;
    try {
      applyRuntimeSnapshot(await controlRuntime('set_speed', simulationSpeed));
      message = tr('Simulation speed changed to {speed}×.', { speed: simulationSpeed });
    } catch (error) {
      message = tr('Speed change failed: {error}', { error: error instanceof Error ? error.message : String(error) });
    }
  }
  async function simulationControl(control: string) {
    if (busyMessage) return;
    try {
      if (!kioskMode && runtimeSnapshot?.mode === 'hardware' && !runtimeSnapshot.control.can_control) {
        message = tr('This browser is view-only. Request control and approve it on the touchscreen.');
        return;
      }
      if (control === 'recover') await recoverInterrupted('restart_current_procedure');
      else if (control === 'discard') await recoverInterrupted('discard');
      else if (control === 'start') {
        if (kioskMode) await startHardwareRuntime();
        else await startSimulation();
      }
      else if (control.startsWith('input:')) {
        const active = runtimeSnapshot?.procedures.find((procedure) => procedure.input);
        if (!active?.input) throw new Error('No active procedure is waiting for input');
        applyRuntimeSnapshot(await provideRuntimeInput(active.input.key, control.slice('input:'.length), active.procedure));
        message = tr('Accepted {choice}; runner continuing.', { choice: control.slice('input:'.length) });
      } else if (control === 'pause') {
        if (runtimeSnapshot?.status === 'paused') await startSimulation();
        else await pauseSimulation();
      } else if (control === 'retry' || control === 'skip') {
        if (control === 'skip' && !await ask(
          tr('Skip failed procedure?'),
          tr('This advances to the next workflow step without completing the current one. All outputs remain off until the next step starts.'),
          tr('SKIP PROCEDURE'),
          true
        )) return;
        busyMessage = control === 'retry' ? 'RETRYING PROCEDURE…' : 'SKIPPING PROCEDURE…';
        try {
          applyRuntimeSnapshot(await controlRuntime(control));
          message = control === 'retry'
            ? tr('Failed state restarted from its safe entry point.')
            : tr('Failed workflow step skipped by the operator.');
        } finally {
          busyMessage = '';
        }
      } else if (control === 'reset' || control === 'restart') {
        if (kioskMode || runtimeSnapshot?.mode === 'hardware') await startHardwareRuntime();
        else await resetSimulation();
      }
      else if (control === 'next_state') {
        if (!await ask(
          tr('Advance to next state?'),
          tr('End {state} now and run its cleanup actions?', { state: runtimeSnapshot?.active_state?.replace(/_/g, ' ') || tr('the current state') }),
          tr('NEXT STATE'),
          true
        )) return;
        applyRuntimeSnapshot(await navigateRuntime('next_state'));
        message = tr('Runner advanced to {state}.', { state: runtimeSnapshot?.active_state?.replace(/_/g, ' ') });
      } else if (control === 'previous_procedure' || control === 'next_procedure') {
        applyRuntimeSnapshot(await navigateRuntime(control === 'previous_procedure' ? 'previous' : 'next'));
        message = tr('Runner moved to {procedure}.', { procedure: runtimeSnapshot?.active_procedure?.replace(/_/g, ' ') });
      } else if (control === 'programs') {
        showPrograms();
      } else if (control === 'abort') {
        if (!await ask(tr('Abort runner?'), runtimeSnapshot?.mode === 'hardware' ? tr('Abort the hardware runner and close all outputs?') : tr('Abort the simulation runner and close all outputs?'), tr('ABORT'), true)) return;
        applyRuntimeSnapshot(await controlRuntime('abort'));
        message = tr('Runner aborted; all modeled outputs were closed.');
      } else if (control === 'close_all') {
        machineStatus = await sendMachineCommand({ command: 'close_all' });
        message = runtimeSnapshot?.mode === 'hardware' ? tr('AVR acknowledged P999.') : tr('Simulation outputs closed by user intervention.');
      } else if (control === 'reset_level') {
        machineStatus = await sendMachineCommand({ command: 'reset_level' });
        message = tr('Level reading reset by user intervention.');
      } else if (control.startsWith('heater_target:')) {
        const [, id, rawTarget] = control.split(':');
        machineStatus = await sendMachineCommand({ device: id, target_C: Number(rawTarget) });
        message = tr('{id} target changed by user intervention.', { id: id.replace(/_/g, ' ') });
      } else if (control.startsWith('toggle:')) {
        const id = control.slice('toggle:'.length);
        machineStatus = await sendMachineCommand({ device: id, action: 'toggle' });
        message = tr('{id} changed by user intervention.', { id: id.replace(/_/g, ' ') });
      }
    } catch (error) {
      message = tr('Runner command failed: {error}', { error: error instanceof Error ? error.message : String(error) });
    }
  }

  async function askForRemoteControl() {
    try {
      await requestRuntimeControl();
      controlRequestSent = true;
      message = tr('Control requested. Approve this browser on the Brewie touchscreen.');
    } catch (error) {
      message = tr('Control request failed: {error}', { error: error instanceof Error ? error.message : String(error) });
    }
  }

  async function answerRemoteControl(allow: boolean) {
    const pending = runtimeSnapshot?.control.pending_request;
    if (!pending) return;
    if (allow) allow = await ask(tr('Allow remote control?'), tr('Give {browser} control of this Brewie for 15 minutes?', { browser: pending.label }), tr('ALLOW'), true);
    try {
      applyRuntimeSnapshot(await permitRuntimeControl(pending.id, allow));
      message = allow ? tr('Remote browser control enabled for 15 minutes.') : tr('Remote browser control denied.');
    } catch (error) {
      message = tr('Control approval failed: {error}', { error: error instanceof Error ? error.message : String(error) });
    }
  }

  async function recoverInterrupted(action: 'discard' | 'restart_current_procedure') {
    const restart = action === 'restart_current_procedure';
    if (!await ask(restart ? tr('Restart procedure?') : tr('Discard interrupted brew?'), restart ? tr('The AVR will be made safe, then the interrupted procedure will restart from its beginning.') : tr('This clears the saved interrupted session. It cannot be restored afterward.'), restart ? tr('RESTART') : tr('DISCARD'), true)) return;
    try { applyRuntimeSnapshot(await recoverRuntime(action)); }
    catch (error) { message = tr('Recovery failed: {error}', { error: error instanceof Error ? error.message : String(error) }); }
  }
  function editNodeMetadata(field: 'label' | 'description', value: string) {
    const nodes = currentGraph.nodes.map((node) => node.id === currentNode.id ? { ...node, [field]: value } : node);
    const updatedGraph = { ...currentGraph, nodes };
    graph.set(updatedGraph);
    selectedNode.set(nodes.find((node) => node.id === currentNode.id) || currentNode);
    nodeDirty = true;
    message = tr('Workflow node changed. Save the node to update {workflow}.', { workflow: currentGraph.name });
  }
  async function saveNodeMetadata() {
    if (!currentNode || !nodeDirty) return;
    try {
      const updated = await updateWorkflowStep(currentGraph.name, currentNode.id, {
        label: currentNode.label,
        description: currentNode.description || ''
      });
      graph.set(updated);
      selectedNode.set(updated.nodes.find((node) => node.id === currentNode.id) || currentNode);
      nodeDirty = false;
      message = tr('Saved workflow node {node}.', { node: currentNode.label });
      await refreshProgramSync();
    } catch (error) {
      message = tr('Save node failed: {error}', { error: error instanceof Error ? error.message : tr('unknown error') });
    }
  }
  async function addProcedureToWorkflow(after?: string) {
    if (!allowNavigation()) return;
    const requested = window.prompt('Procedure ID (lowercase snake_case):', 'new_procedure');
    if (requested === null) return;
    const procedureId = requested.trim();
    if (!/^[a-z][a-z0-9_]*$/.test(procedureId)) {
      message = tr('Procedure IDs must use lowercase snake_case.');
      return;
    }
    const defaultLabel = procedureId.replace(/_/g, ' ');
    const requestedLabel = window.prompt('Workflow label:', defaultLabel);
    if (requestedLabel === null) return;
    const label = requestedLabel.trim() || defaultLabel;
    try {
      const wasEmpty = currentGraph.nodes.length === 0;
      const existing = await loadProcedure(procedureId);
      if (!existing) await createProcedure(procedureId, label);
      const updated = await addWorkflowStep(currentGraph.name, {
        id: procedureId,
        label,
        procedure: procedureId,
        ...(after ? { after } : {})
      });
      graph.set(updated);
      if (wasEmpty && updated.nodes[0]) {
        selectedNode.set(updated.nodes[0]);
        selectedProcedure.set(await loadProcedure(updated.nodes[0].procedure));
      }
      message = after ? tr('Added {procedure} after {after}.', { procedure: procedureId, after }) : tr('Added {procedure} at the end of the workflow.', { procedure: procedureId });
    } catch (error) {
      message = tr('Add procedure failed: {error}', { error: error instanceof Error ? error.message : tr('unknown error') });
    }
  }
  async function removeCurrentWorkflowStep() {
    if (!currentNode || !allowNavigation()) return;
    if (!window.confirm(`Remove ${currentNode.label} from the brew workflow? Its procedure file will be preserved.`)) return;
    try {
      const removedId = currentNode.id;
      const updated = await removeWorkflowStep(currentGraph.name, removedId);
      graph.set(updated);
      selectedProcedure.set(null);
      selectedNode.set(updated.nodes[0]);
      selectedState = '';
      editorMode.set('overview');
      message = tr('Removed {procedure} from the workflow; its procedure definition was preserved.', { procedure: removedId });
    } catch (error) {
      message = tr('Remove procedure failed: {error}', { error: error instanceof Error ? error.message : tr('unknown error') });
    }
  }
  function selectState(id: string) { selectedState = id; message = tr('Selected state {state}.', { state: id }); }
  function renameState(value: string) {
    if (!currentProcedure) return;
    const oldId = selectedState || currentProcedure.start_state;
    const newId = value.trim();
    if (!/^[a-z][a-z0-9_]*$/.test(newId)) {
      message = tr('State names must use lowercase snake_case.');
      return;
    }
    if (newId !== oldId && currentProcedure.states.some((state) => state.id === newId)) {
      message = tr('State {newId} already exists.', { newId: newId });
      return;
    }
    if (newId === oldId) return;
    const states = currentProcedure.states.map((state) => ({
      ...state,
      id: state.id === oldId ? newId : state.id,
      transitions: state.transitions.map((transition) => ({
        ...transition,
        then: transition.then === oldId ? newId : transition.then,
        ...(transition.default === oldId ? { default: newId } : {})
      }))
    }));
    currentProcedure = {
      ...currentProcedure,
      states,
      start_state: currentProcedure.start_state === oldId ? newId : currentProcedure.start_state,
      error_handler: currentProcedure.error_handler === oldId ? newId : currentProcedure.error_handler
    };
    selectedState = newId;
    selectedProcedure.set(currentProcedure);
    procedureDirty = true;
    message = tr('Renamed {oldId} to {newId}; transition targets were updated.', { oldId: oldId, newId: newId });
  }
  function reorderState(sourceIndex: number, targetIndex: number) {
    if (!currentProcedure) return;
    if (sourceIndex < 0 || targetIndex < 0 || sourceIndex >= currentProcedure.states.length || targetIndex >= currentProcedure.states.length) return;
    const states = [...currentProcedure.states];
    const [state] = states.splice(sourceIndex, 1);
    states.splice(targetIndex, 0, state);
    currentProcedure = { ...currentProcedure, states };
    selectedProcedure.set(currentProcedure);
    procedureDirty = true;
    message = tr('Moved {id}; execution still begins at {start}.', { id: state.id, start: currentProcedure.start_state });
  }
  function addState() {
    if (!currentProcedure) return;
    const procedure = currentProcedure;
    const existing = new Set(procedure.states.map((state) => state.id));
    let suffix = 1;
    let id = 'new_state';
    while (existing.has(id)) id = `new_state_${++suffix}`;
    const states = [...procedure.states];
    states.push({
      id,
      description: 'Describe what this state does.',
      actions: [],
      transitions: []
    });
    currentProcedure = { ...procedure, states };
    selectedState = id;
    selectedProcedure.set(currentProcedure);
    procedureDirty = true;
    message = tr('Added {id}. Rename it and define its actions and transitions.', { id: id });
  }
  function removeState(requestedStateId?: string) {
    if (!currentProcedure) return;
    const activeStateId = selectedState || currentProcedure.start_state;
    const stateId = requestedStateId || selectedState || currentProcedure.start_state;
    if (currentProcedure.states.length <= 1) {
      message = tr('A procedure must contain at least one state.');
      return;
    }
    if (!window.confirm(`Remove state ${stateId}? Incoming transitions to it will also be removed.`)) return;
    const index = currentProcedure.states.findIndex((state) => state.id === stateId);
    if (index < 0) return;
    let removedTransitions = 0;
    const states = currentProcedure.states
      .filter((state) => state.id !== stateId)
      .map((state) => ({
        ...state,
        transitions: state.transitions.filter((transition) => {
          const keep = transition.then !== stateId && transition.default !== stateId;
          if (!keep) removedTransitions += 1;
          return keep;
        })
      }));
    const replacement = states[Math.min(index, states.length - 1)].id;
    currentProcedure = {
      ...currentProcedure,
      states,
      start_state: currentProcedure.start_state === stateId ? replacement : currentProcedure.start_state,
      error_handler: currentProcedure.error_handler === stateId ? undefined : currentProcedure.error_handler
    };
    if (activeStateId === stateId) selectedState = replacement;
    selectedProcedure.set(currentProcedure);
    procedureDirty = true;
    message = removedTransitions ? tr('Removed {state} and {count} incoming transition(s).', { state: stateId, count: removedTransitions }) : tr('Removed {state}.', { state: stateId });
  }
  function editState(field: string, index: number, value: string) {
    if (!currentProcedure) return;
    const stateId = selectedState || currentProcedure.start_state;
    const states = currentProcedure.states.map((state) => {
      if (state.id !== stateId) return state;
      if (field === 'description') return { ...state, description: value };
      if (field === 'timeout_s') return { ...state, timeout_s: value || undefined };
      if (field === 'action') {
        try {
          const actions = [...state.actions];
          actions[index] = JSON.parse(value);
          return { ...state, actions };
        } catch {
          message = tr('Action must contain valid JSON.');
          return state;
        }
      }
      if (field === 'action-add') {
        return { ...state, actions: [...state.actions, { notify_user: { text: 'New action' } }] };
      }
      if (field === 'action-remove') {
        return { ...state, actions: state.actions.filter((_, actionIndex) => actionIndex !== index) };
      }
      if (field === 'on-exit') {
        try {
          const on_exit = [...(state.on_exit || [])];
          on_exit[index] = JSON.parse(value);
          return { ...state, on_exit };
        } catch {
          message = tr('On-exit action must contain valid JSON.');
          return state;
        }
      }
      if (field === 'on-exit-add') {
        return {
          ...state,
          on_exit: [...(state.on_exit || []), { set_valve: { valve: 'boil_inlet_valve', state: 'closed' } }]
        };
      }
      if (field === 'on-exit-remove') {
        return { ...state, on_exit: (state.on_exit || []).filter((_, actionIndex) => actionIndex !== index) };
      }
      if (field === 'transition-condition') {
        const transitions = state.transitions.map((transition, transitionIndex) => transitionIndex === index
          ? (value === 'default' ? { ...transition, condition: undefined, default: transition.then } : { ...transition, condition: value, default: undefined })
          : transition);
        return { ...state, transitions };
      }
      if (field === 'transition-target') {
        const transitions = state.transitions.map((transition, transitionIndex) => transitionIndex === index ? { ...transition, then: value } : transition);
        return { ...state, transitions };
      }
      if (field === 'transition-add') {
        return { ...state, transitions: [...state.transitions, { condition: '', then: '' }] };
      }
      if (field === 'transition-remove') {
        return { ...state, transitions: state.transitions.filter((_, transitionIndex) => transitionIndex !== index) };
      }
      if (field === 'transition-move') {
        const targetIndex = Number(value);
        if (!Number.isInteger(targetIndex) || targetIndex < 0 || targetIndex >= state.transitions.length) return state;
        const transitions = [...state.transitions];
        const [transition] = transitions.splice(index, 1);
        transitions.splice(targetIndex, 0, transition);
        return { ...state, transitions };
      }
      return state;
    });
    currentProcedure = { ...currentProcedure, states };
    selectedProcedure.set(currentProcedure);
    procedureDirty = true;
    message = tr('Draft changed for {procedure}. Validate before saving.', { procedure: currentProcedure.name });
  }
  async function validateCurrent() {
    if (!currentProcedure) return;
    const resourceName = currentNode.procedure || currentProcedure.name;
    const result = await validateDraft(resourceName, { ...currentProcedure, name: resourceName });
    message = result.valid ? tr('Draft is valid.') : tr('Draft has {count} validation issue(s).', { count: result.issues.length });
  }
  async function saveCurrent() {
    if (!currentProcedure) return;
    try {
      const resourceName = currentNode.procedure || currentProcedure.name;
      const savedProcedure = { ...currentProcedure, name: resourceName };
      await saveProcedure(resourceName, savedProcedure);
      currentProcedure = savedProcedure;
      selectedProcedure.set(savedProcedure);
      procedureDirty = false;
      message = tr('Saved {name}.', { name: resourceName });
      await refreshProgramSync();
    } catch (error) {
      message = tr('Save failed: {error}', { error: error instanceof Error ? error.message : tr('unknown error') });
    }
  }
</script>

<svelte:head><title>{$t('BrewieNext Procedure Studio')}</title></svelte:head>

{#if kioskMode}
  <main class="kiosk-layout" aria-label={$t('Brewie hardware display')}>
    {#if mode === 'programs'}
      <ProgramScreen {programs} onSelect={openProgram} />
    {:else}
      <BrewieScreen session={currentSession} machine={machineStatus} onControl={simulationControl} />
    {/if}
    {#if dialog}
      <ConfirmDialog title={dialog.title} message={dialog.message} confirmLabel={dialog.confirmLabel} danger={dialog.danger} onConfirm={() => closeDialog(true)} onCancel={() => closeDialog(false)} />
    {/if}
    {#if busyMessage}
      <BusyOverlay message={$t(busyMessage)} detail={busyMessage === 'STARTING BREW…' ? $t('Making the machine safe and initializing the AVR. Please wait.') : $t('Confirming safe outputs before changing workflow state.')} />
    {/if}
    <PairingPanel kiosk />
    <LanguageSwitch follow />
  </main>
{:else}
<div class="app-shell">
  <header class="topbar">
    <div><div class="brand">BREWIE<span>NEXT</span></div><div class="subtitle">{$t('Procedure Studio')}</div></div>
    <nav>
      <button class:active={mode === 'programs'} on:click={showPrograms}>{$t('Programs')}</button>
      <button class:active={mode === 'recipes'} on:click={showRecipes}>{$t('Recipes')}</button>
      <button class:active={mode === 'runtime'} on:click={showRuntime} disabled={programs.find((program) => program.workflow === currentGraph.name)?.status === 'design'}>{$t('Live brew')}</button>
      {#if programSync}
        <span class="sync-status">{programSyncLabel($language)}</span>
        <button on:click={loadFromGitHub} disabled={!programSync.configured || !programSync.load_allowed || programSyncBusy}>{$t('Load')}</button>
        <button class="primary" on:click={saveToGitHub} disabled={!programSync.configured || !programSync.initialized || programSyncBusy}>{$t('Save GitHub')}</button>
      {/if}
      <span class="connection">● {$t('LOCAL')}</span>
      <LanguageSwitch />
    </nav>
  </header>

  <div class="notice">{$t(message)}</div>

  {#if mode === 'programs'}
    <main class="programs-layout" style:--sidebar-width={`${sidebarWidth}px`}>
      <ProgramCatalog {programs} onOpen={openProgram} />
      <aside class="runtime-sidebar program-previews">
        <SidebarResizer bind:width={sidebarWidth} />
        <div class="runtime-popup"><div class="eyebrow">{$t('LOCAL BREWIE SCREEN · PROGRAMS')}</div><ScaledScreen label={$t('local Brewie screen')}><ProgramScreen {programs} onSelect={openProgram} /></ScaledScreen></div>
        <div class="runtime-popup"><div class="eyebrow">{$t('BREWMASTER STATUS · READY')}</div><ScaledScreen label={$t('Brewmaster status')}><BrewieScreen session={currentSession} machine={machineStatus} onControl={simulationControl} initialView="machine" /></ScaledScreen></div>
      </aside>
    </main>
  {:else if mode === 'recipes'}
    <main class="recipe-layout">
      <RecipeEditor recipes={recipes} recipe={currentRecipe} onSelect={selectRecipe} onChange={editRecipe} onValidate={validateCurrentRecipe} onSave={saveCurrentRecipe} onUse={useCurrentRecipe} onNew={newRecipe} />
    </main>
  {:else if mode === 'runtime'}
    <main class="runtime-layout" style:--sidebar-width={`${sidebarWidth}px`}>
      <section class="runtime-graph">
        {#if runtimeSnapshot && !runtimeSnapshot.control.can_control}
          <div class="control-banner"><span>{controlRequestSent ? $t('Waiting for touchscreen approval…') : runtimeSnapshot.mode === 'hardware' ? $t('Remote browser is monitoring only.') : $t('Hardware control requires touchscreen approval.')}</span><div class="actions"><button class="primary" disabled={controlRequestSent} on:click={askForRemoteControl}>{$t('Request control')}</button></div></div>
        {:else if runtimeSnapshot?.control.can_control && runtimeSnapshot?.control.controller === 'browser'}
          <div class="control-banner"><span>{$t('Remote machine control permitted for this browser.')}</span></div>
        {/if}
        <div class="section-heading runtime-heading">
          <div><div class="eyebrow">{$t('LIVE ORCHESTRATION · {status}', { status: runtimeSnapshot ? $t(runtimeSnapshot.status.toUpperCase()) : $t('READY') })}</div><h1>{currentGraph.name}</h1></div>
          <div class="simulation-controls">
            <button class="primary" on:click={simulationRunning ? pauseSimulation : startSimulation}>{simulationRunning ? $t('Pause') : runtimeSnapshot?.status === 'paused' ? $t('Resume') : runtimeSnapshot?.status === 'waiting_for_input' ? $t('Waiting for input') : $t('Start simulation')}</button>
            <button on:click={resetSimulation}>{$t('Reset')}</button>
            <label>{$t('Speed')}
              <select bind:value={simulationSpeed} on:change={setRuntimeSpeed} disabled={runtimeSnapshot?.mode === 'hardware'}>
                <option value={1}>1×</option><option value={10}>10×</option><option value={30}>30×</option><option value={60}>60× · 5 h → 5 min</option><option value={120}>120×</option>
              </select>
            </label>
            <button class="danger" on:click={startHardwareRuntime}>{$t('Start hardware')}</button>
            <button on:click={showOverview}>{$t('Back to editor')}</button>
          </div>
        </div>
        <div class="simulation-status">
          <div><strong>{runtimeSnapshot?.active_procedure ? $pt(runtimeSnapshot.active_procedure.replace(/_/g, ' ')) : $t('Ready')}</strong><span>{runtimeSnapshot?.active_state || $t('Runner not started')}</span></div>
          <div class="simulation-clock"><strong>{formatSimulationTime(simulationElapsed)}</strong><span>/ {formatSimulationTime(simulationPlan?.totalSeconds || 0)}</span></div>
          <div class="simulation-progress"><span style={`width:${runtimeSnapshot ? (runtimeSnapshot.step_index + (runtimeSnapshot.screen.progress || 0) / 100) / Math.max(1, runtimeSnapshot.step_count) * 100 : 0}%`}></span></div>
          <div class="simulation-timeline" aria-label={$t('Simulated brew procedure timing')}>
            {#each simulationSegments() as segment}
              <span class:active={simulationElapsed >= segment.start && simulationElapsed < segment.end} class:complete={simulationElapsed >= segment.end} style={`width:${simulationPlan ? (segment.end - segment.start) / simulationPlan.totalSeconds * 100 : 0}%`} title={`${$pt(segment.label)} · ${formatSimulationTime(segment.end - segment.start)}`}></span>
            {/each}
          </div>
        </div>
        <GraphCanvas graph={currentGraph} activeNode={currentSession.active_node} activeNodes={runtimeSnapshot?.active_nodes || [currentSession.active_node]} completedNodes={runtimeSnapshot?.completed_nodes || []} skippedNodes={runtimeSnapshot?.skipped_nodes || []} onSelect={selectNode} />
      </section>
      <aside class="runtime-sidebar">
        <SidebarResizer bind:width={sidebarWidth} />
        <div class="runtime-popup"><div class="eyebrow">{$t('LOCAL BREWIE SCREEN · {procedure}', { procedure: $pt((currentSession.active_procedure || '').replace(/_/g, ' ')) })}</div><ScaledScreen label={$t('local Brewie screen')}><BrewieScreen session={currentSession} machine={machineStatus} onControl={simulationControl} /></ScaledScreen></div>
        <div class="runtime-popup"><div class="eyebrow">{$t('BREWMASTER STATUS · {mode}', { mode: runtimeSnapshot?.mode ? $t(runtimeSnapshot.mode.toUpperCase()) : $t('READY') })}</div><ScaledScreen label={$t('Brewmaster status')}><BrewieScreen session={currentSession} machine={machineStatus} onControl={simulationControl} initialView="machine" /></ScaledScreen></div>
      </aside>
    </main>
  {:else if mode === 'procedure' && currentProcedure}
    <main class="procedure-layout">
      <section class="workspace">
        <div class="section-heading"><div><button on:click={showOverview}>{$t('← Workflow')}</button><div class="eyebrow">{$t('SUBPROCEDURE')}</div><h1>{currentProcedure.name}</h1></div><div class="workflow-actions"><button on:click={() => addProcedureToWorkflow(currentNode.id)}>{$t('+ Procedure after')}</button><button class="danger" on:click={removeCurrentWorkflowStep}>{$t('Remove from workflow')}</button><button class="primary" on:click={validateCurrent}>{$t('Validate procedure')}</button></div></div>
        <ProcedureStateGraph procedure={currentProcedure} selectedState={selectedState || currentProcedure.start_state} onSelect={selectState} onReorder={reorderState} onAdd={addState} onRemove={removeState} />
      </section>
      <StateInspector node={currentNode} procedure={currentProcedure} selectedStateId={selectedState || currentProcedure.start_state} onStateEdit={editState} onStateRename={renameState} onNodeEdit={editNodeMetadata} onNodeSave={saveNodeMetadata} onValidate={validateCurrent} onSave={saveCurrent} />
    </main>
  {:else}
    <main class="studio-layout">
      <section class="workspace">
        <div class="section-heading"><div><button on:click={showPrograms}>{$t('← Programs')}</button><div class="eyebrow">{$t('ORDERED MACHINE WORKFLOW')}{programs.find((program) => program.workflow === currentGraph.name)?.status === 'design' ? $t(' · DRAFT') : ''}</div><h1>{$pt(currentGraph.description)}</h1></div><div class="workflow-actions"><button on:click={() => addProcedureToWorkflow()}>{$t('+ Procedure at end')}</button><button class="primary">{$t('Validate workflow')}</button></div></div>
        <GraphCanvas graph={currentGraph} activeNode={currentSession.active_node} onSelect={selectNode} />
      </section>
      {#if currentGraph.nodes.length}
        <StateInspector node={currentNode} procedure={currentProcedure} selectedStateId={selectedState} onStateEdit={editState} onStateRename={renameState} onNodeEdit={editNodeMetadata} onNodeSave={saveNodeMetadata} onValidate={validateCurrent} onSave={saveCurrent} />
      {:else}
        <aside class="inspector"><div class="eyebrow">{$t('EMPTY WORKFLOW')}</div><h2>{$t('Start with a procedure')}</h2><p class="muted">{$t('Use “+ Procedure at end” to create or reuse the first procedure in this program.')}</p></aside>
      {/if}
    </main>
  {/if}

  <footer><span>{$t('Draft / validated before save')}</span><span>{$t('Safety-critical execution remains on the engine')}</span></footer>
  {#if dialog}
    <ConfirmDialog title={dialog.title} message={dialog.message} confirmLabel={dialog.confirmLabel} danger={dialog.danger} onConfirm={() => closeDialog(true)} onCancel={() => closeDialog(false)} />
  {/if}
  {#if busyMessage}
    <BusyOverlay message={$t(busyMessage)} detail={$t('Making the machine safe and initializing the AVR. Please wait.')} />
  {/if}
  <PairingPanel />
</div>
{/if}
