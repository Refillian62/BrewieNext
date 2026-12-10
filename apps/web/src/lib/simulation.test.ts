import { describe, expect, it } from 'vitest';
import { demoGraph, type Recipe } from './model';
import { buildSimulationPlan, createIdleMachineStatus, simulationSnapshot } from './simulation';

// Mirrors fixtures/recipes/development_test.yml.
const recipe: Recipe = {
  schema_version: 1,
  id: 'development_test',
  name: 'Firestarter Brew Recipe',
  batch_volume_L: 20,
  water: { mash_volume_L: 15, sparge_volume_L: 10 },
  fermentables: [{ name: 'Pale malt', amount_kg: 4.5, bag: 1 }],
  mash: {
    mash_in_temperature_C: 63,
    steps: [
      { name: 'Saccharification', target_temperature_C: 67, duration_min: 60 },
      { name: 'Mash out', target_temperature_C: 76, duration_min: 10 }
    ]
  },
  sparge: { target_temperature_C: 78, cycle_count: 5 },
  boil: {
    duration_min: 100,
    target_temperature_C: 100,
    hop_additions: [
      { cage: 1, hop: 'Bittering hop', amount_g: 20, minutes_remaining: 60 },
      { cage: 2, hop: 'Mid-boil hop', amount_g: 15, minutes_remaining: 30 },
      { cage: 3, hop: 'Aroma hop', amount_g: 15, minutes_remaining: 10 },
      { cage: 4, hop: '', amount_g: 0, minutes_remaining: 5 }
    ]
  },
  cooling: { target_temperature_C: 25 },
  sedimentation: { duration_min: 20 }
} as Recipe;

describe('idle machine', () => {
  it('starts with every valve closed and every heater and pump off', () => {
    const machine = createIdleMachineStatus();
    expect(Object.values(machine.valves).every((open) => !open)).toBe(true);
    expect(Object.values(machine.pumps).every((on) => !on)).toBe(true);
    expect(Object.values(machine.heaters).every((heater) => !heater.active)).toBe(true);
  });
});

describe('simulation plan', () => {
  const plan = buildSimulationPlan(demoGraph, recipe, {});

  it('covers the whole brew from preparation to transfer', () => {
    expect(plan.steps[0].procedure).toBe('prepare_brew');
    expect(plan.steps[plan.steps.length - 1].procedure).toBe('transfer_to_fermenter');
    expect(plan.totalSeconds).toBe(plan.steps.reduce((sum, step) => sum + step.durationS, 0));
  });

  it('uses one sparge drain per configured cycle', () => {
    expect(plan.steps.filter((step) => step.state === 'drain_mash_to_boil')).toHaveLength(5);
  });

  it('honours the manual water fill choice', () => {
    const manual = buildSimulationPlan(demoGraph, recipe, {}, { 'fill_mash_water:prompt_water_fill_method': 'manual' });
    expect(manual.steps.some((step) => step.procedure === 'fill_mash_water' && step.state === 'fill_manually')).toBe(true);
  });

  it('reports the first step at the start and completion at the end', () => {
    expect(simulationSnapshot(plan, recipe, 0).activeStep.procedure).toBe('prepare_brew');
    const done = simulationSnapshot(plan, recipe, plan.totalSeconds);
    expect(done.session.status).toBe('complete');
    expect(done.progress).toBe(100);
  });

  it('never models a tank above the 105 C heater safety cutoff', () => {
    for (let t = 0; t <= plan.totalSeconds; t += 60) {
      const { machine } = simulationSnapshot(plan, recipe, t);
      expect(machine.sensors.tempMashC).toBeLessThan(105);
      expect(machine.sensors.tempBoilC).toBeLessThan(105);
    }
  });

  it('clamps time outside the brew', () => {
    expect(simulationSnapshot(plan, recipe, -50).elapsedSeconds).toBe(0);
    expect(simulationSnapshot(plan, recipe, plan.totalSeconds + 999).elapsedSeconds).toBe(plan.totalSeconds);
  });
});
