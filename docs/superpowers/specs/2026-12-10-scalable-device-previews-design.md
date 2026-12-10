# Scalable device previews in the browser studio — design

## Intent
While working in Procedure Studio in a desktop browser, the two touchscreen
replicas in the right-hand column (local Brewie screen and Brewmaster status)
are drawn at the device's native 272×480 px in a fixed 340 px column, so they
are hard to read and use. Make them as large as the user wants while still
showing exactly what the real touchscreen shows.

## Approaches
- **A. Scale the replicas + resizable column + enlarge button (chosen).**
  Smallest change, keeps the previews pixel-faithful to the device.
- B. Browser-only dashboard panels. Most modern, but creates a second UI that
  can drift from the real touchscreen. Possible later addition.
- C. Collapsible column plus a full-width machine tab. Middle ground.

## Design
- **Resizable column** on the Programs and Live brew pages: a drag handle on
  the column's left edge (also arrow keys; double-click resets). Width is
  clamped between 320 px and 65 % of the window and remembered in the
  browser (localStorage, failures ignored).
- **Scaled screens:** each replica sits in a wrapper that scales it with a
  CSS transform to fill the available width (from 0.75× up to 2.5×), and
  reserves the scaled height so nothing overlaps. When the column is wide
  enough the two screens sit side by side.
- **Enlarge (⤢):** each screen gets a button that shows that same screen,
  fitted to the window, in an overlay; Esc or ✕ closes it. The same component
  instance is enlarged, so its state (view, keypad, etc.) is kept.

## Non-goals
- No change to the real Brewie touchscreen (kiosk mode) or to what the
  replica screens contain.
- No change to the touch-coordinate handling used by the rotated kiosk.

## Constraints
- Kiosk (old Qt WebKit) never renders these wrappers.
- Tests: Vitest for the scale and width calculations and the enlarge
  behaviour; a browser screenshot check at several widths.

## Left to the builder
Exact styling of the handle and enlarge button, within the existing theme.
