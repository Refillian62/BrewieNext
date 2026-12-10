# Scalable Device Previews Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let the browser studio's touchscreen replicas grow with a resizable right column and open enlarged, without changing the kiosk.

**Architecture:** Pure layout maths in `lib/previewLayout.ts`; a `ScaledScreen` wrapper that scales its slotted replica with a CSS transform and can enlarge itself into an overlay; a `SidebarResizer` handle that sets a CSS variable for the column width. `App.svelte` uses both only in the browser (non-kiosk) sidebars.

**Tech Stack:** Svelte 5 (legacy component syntax, as in the project), TypeScript, Vitest + Testing Library + jsdom.

**Spec:** `docs/superpowers/specs/2026-12-10-scalable-device-previews-design.md`

## Global Constraints

- Column width clamped between 320 px and 65 % of the window; remembered in localStorage (failures ignored); double-click resets to 340 px.
- Replica scale between 0.75× and 2.5×; replica base size 272×480 plus 5 px border each side (282×490).
- Enlarged screen fitted to the window; Esc or ✕ closes; same component instance (state kept).
- No change to kiosk mode, `BrewieScreen.svelte`/`ProgramScreen.svelte` internals or touch handling.
- English code comments and commit messages (BESLUITEN.md, 2026-12-10).

## Review Focus

- Window narrower than 320 / 0.65 ≈ 492 px: clamp must return 320, not a value below it.
- Stored width larger than the current window (opened on a smaller screen): clamp on load and on window resize.
- `ResizeObserver` missing (jsdom, old browsers): scale falls back to 1, no crash.
- Below the existing 1100 px breakpoint the layout is single-column: handle hidden, width variable ignored.
- Esc while not enlarged must not affect other dialogs (listener only active while enlarged).

---

### Task 1: Layout maths

**Files:**
- Create: `apps/web/src/lib/previewLayout.ts`
- Test: `apps/web/src/lib/previewLayout.test.ts`

**Interfaces:**
- Produces: `SCREEN_BASE_WIDTH = 282`, `SCREEN_BASE_HEIGHT = 490`, `DEFAULT_SIDEBAR_WIDTH = 340`, `MIN_SCALE = 0.75`, `MAX_SCALE = 2.5`;
  `computePreviewScale(availableWidth: number, availableHeight?: number): number`;
  `clampSidebarWidth(width: number, windowWidth: number): number`;
  `loadSidebarWidth(windowWidth: number): number` (stored or default, clamped);
  `saveSidebarWidth(width: number): void` (key `brewie-sidebar-width`).

- [ ] **Step 1: Write failing tests** — `computePreviewScale(282)` → 1; `(141)` → 0.75; `(10000)` → 2.5; `(564, 490)` → 1 (height limits); `(NaN)`/`(0)` → 1. `clampSidebarWidth(200, 1600)` → 320; `(2000, 1600)` → 1040; `(500, 400)` → 320. `loadSidebarWidth(1600)` with nothing stored → 340; with `"900"` stored → 900; with `"5000"` → 1040; with `"abc"` → 340; `saveSidebarWidth` when `localStorage.setItem` throws → no throw.
- [ ] **Step 2: Run** `npx vitest run src/lib/previewLayout.test.ts` in `apps/web` — expect FAIL (module missing).
- [ ] **Step 3: Implement** the exports above; scale = min(width/282, height/490 when given), clamped to [0.75, 2.5], non-finite or ≤0 input → 1.
- [ ] **Step 4: Run** the same command — expect PASS.
- [ ] **Step 5: Commit** `Add layout maths for scalable device previews`.

### Task 2: ScaledScreen wrapper

**Files:**
- Create: `apps/web/src/components/ScaledScreen.svelte`
- Modify: `apps/web/src/styles.css` (append `.scaled-screen*` rules)
- Test: `apps/web/src/components/ScaledScreen.test.ts`

**Interfaces:**
- Consumes: `computePreviewScale`, `SCREEN_BASE_WIDTH`, `SCREEN_BASE_HEIGHT` (Task 1).
- Produces: `<ScaledScreen label="…">slot</ScaledScreen>`; prop `label: string` (used in button/overlay aria-labels).

- [ ] **Step 1: Write failing tests** — renders slot content; with no `ResizeObserver` the inner element has `transform: scale(1)`; with a stubbed `ResizeObserver` reporting width 564 → `scale(2)` and the wrapper height `980px`; clicking the button named `Enlarge <label>` adds class `expanded` and shows a button `Close <label>`; Esc closes it; Esc when not expanded does nothing; the slotted element is the same DOM node before and after enlarging.
- [ ] **Step 2: Run** `npx vitest run src/components/ScaledScreen.test.ts` — expect FAIL.
- [ ] **Step 3: Implement**: wrapper measures its own width with `ResizeObserver` (guarded); when expanded, it becomes a fixed overlay and measures the window (minus padding) instead; inner box keeps 282×490, `transform-origin: top left` and the scale; outer height reserves `490 × scale`. Keydown listener on `window` only while expanded. The `.brewie-screen` default `margin: 1rem auto` must be neutralised inside the wrapper so sizes match.
- [ ] **Step 4: Run** — expect PASS.
- [ ] **Step 5: Commit** `Add ScaledScreen wrapper with enlarge overlay`.

### Task 3: SidebarResizer and App wiring

**Files:**
- Create: `apps/web/src/components/SidebarResizer.svelte`
- Modify: `apps/web/src/App.svelte` (two browser `<aside class="runtime-sidebar">` blocks, layout element style), `apps/web/src/styles.css` (`.programs-layout`/`.runtime-layout` columns use `var(--sidebar-width, 340px)`; sidebar uses `repeat(auto-fit, minmax(300px, 1fr))`; handle hidden under 1100 px)
- Test: `apps/web/src/components/SidebarResizer.test.ts`

**Interfaces:**
- Consumes: `clampSidebarWidth`, `loadSidebarWidth`, `saveSidebarWidth`, `DEFAULT_SIDEBAR_WIDTH` (Task 1); `ScaledScreen` (Task 2).
- Produces: `<SidebarResizer bind:width />`, `width: number` in px.

- [ ] **Step 1: Write failing tests** — handle is a `separator` with `aria-orientation="vertical"` and `aria-valuenow`; dragging left by 100 px (pointerdown/move/up) increases width by 100 and saves it; ArrowLeft/ArrowRight change width by 20; double-click resets to 340; widths stay within the clamp for a 1600 px window.
- [ ] **Step 2: Run** `npx vitest run src/components/SidebarResizer.test.ts` — expect FAIL.
- [ ] **Step 3: Implement** the resizer (pointer capture, window `resize` re-clamps) and wire App: `let sidebarWidth = loadSidebarWidth(window.innerWidth)`, `style="--sidebar-width: {sidebarWidth}px"` on the two layouts, resizer inside each browser aside, each replica wrapped in `ScaledScreen`. Kiosk markup untouched.
- [ ] **Step 4: Run** `npm run verify` at the repo root — expect svelte-check 0 errors, all backend and web tests pass, build OK.
- [ ] **Step 5: Browser check** with Playwright against `npm run dev` at 1280, 1600 and 1920 px: default, column dragged wide (screens side by side), and an enlarged screen; save screenshots.
- [ ] **Step 6: Commit** `Make device previews resizable and enlargeable`.
