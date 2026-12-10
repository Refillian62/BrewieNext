# English/Dutch language switch — design

## Intent
The user wants to use BrewieNext in Dutch: the app's own texts (buttons,
menus, dialogs) and the brewing-program texts (step instructions, readout
labels such as "Mash temperature", workflow and program names), with an
EN | NL switch.

## Approaches
- App texts only — smallest, but the texts seen most while brewing stay English.
- **App texts and program texts via a translation list in the app (chosen).**
  Program files in BrewieNextProcedures stay untouched, so maintainer
  updates keep working; a new or changed program text shows in English until
  it is added to the list.
- Translating the program files themselves — rejected: conflicts with every
  maintainer update.

## Design
- `lib/i18n.ts`: `language` store (`en`/`nl`), `t(text, params)` with the
  English text as key, `{name}` placeholders, English fallback for anything
  missing. Choice remembered in the browser (`brewie-language`).
- Dictionaries: `lib/i18n/nl.ts` (app texts) and `lib/i18n/programs.nl.ts`
  (program texts). Exact-match lookup on trimmed text; units stay as they are.
- Program texts are translated where they are shown (touchscreen replicas,
  real touchscreen, workflow graph, program lists). The procedure editor
  keeps showing and editing the original English source text.
- EN | NL switch in the studio top bar. The choice is also stored on the
  Brewie (`/api/ui-state` key `language`) so the touchscreen follows it;
  saving it never triggers the pairing dialog.
- Tests: core behaviour; every literal passed to `t(...)` has a Dutch entry;
  every display text in the pinned program release has a Dutch entry.

## Non-goals
Translating backend log output, the procedure editor's source fields, or
recipe content typed by the user.
