# MIDI Workflow Recovery

This module **audits**, but does not install, import, run or silently repair, MIDI
Editor actions. It is designed for clean operating-system reinstalls, where
the old action definitions may refer to scripts or native extensions not yet
available on the new machine.

## Data sources

- `reaper-menu.ini`: active REAPER menus and toolbars when present.
- `MenuSets/*.ReaperMenu`: exported menu sets, including the MIDI piano-roll
  right-click chords/scales/arpeggios menu.
- `reaper-kb.ini`: registered Custom Actions and script action definitions.
- `KeyMaps/*.ReaperKeyMap`: exported action sets. **Keep matching Menu and
  KeyMap files together.** Do not import them independently in a clean REAPER.
- `Scripts/`: scripts that have been saved inside the REAPER resource directory.
- `UserPlugins/`: native extensions such as SWS and ReaPack (still quarantined
  under `NeedsReview/` on restore).

## How to run

```console
python -m reaper_timecapsule midi-audit
python -m reaper_timecapsule midi-audit "/path/to/REAPER"
```

Or use **MIDI Audit** in the Time Capsule desktop GUI.

The audit uses the **MIDI piano roll context** REAPER action section (32060).
It resolves Custom Action identifiers and supported ReaScript command IDs
against saved `ACT` or `SCR` definitions, checks whether referenced script
files were saved, and flags absolute paths that need remapping after an OS
reinstall. Exact script-path spelling is required for a saved-file match; a
case-only mismatch is reported as `case-mismatch-requires-review` rather than
assumed portable across case-sensitive and case-insensitive volumes. The report
uses the existing `missing-dependencies` status for script-path issues, including
this review case; it does not assert that the file is absent on every platform.
Relative Scripts-folder paths and Windows path separators remain supported.
Unrecognized action-record formats remain explicit parse findings.

Other extension actions (for example SWS commands beginning with `_SWS`)
are recorded as **unverified**, not assumed available. Script presence does
not imply the script runs correctly, and matching Custom Action IDs do not
prove the toolbar/menu has been activated by REAPER.

The report includes static `toolbar_icon_dependencies` for floating MIDI and
MIDI piano-roll toolbars. Matching `icon_N`/`item_N` entries resolve to saved
`Data/toolbar_icons/*.png` files without following links. Absent files require
review because REAPER or the installed theme may supply them. Duplicate/orphan
bindings and unsafe references are reported, with bounded details and full counts.
The audit checks the PNG signature, IHDR length, dimensions and IHDR CRC.
Backup uses the first 33 bytes copied into the ZIP. Pixel data is not decoded.
Root menu and keyboard registration filenames are matched case-insensitively.
`issue_counts.extension_commands` counts distinct unverified extension commands
even when the detail list is truncated.

`runtime_validation.status` remains `not-performed` in every static audit. Use the
separate [isolated smoke workflow](REAPER_SMOKE_TEST.md) for a repeatable synthetic
REAPER check. It is never run automatically against the audited profile.

## Scope / known limitations

- No automatic import or action-ID remapping in this release.
- Other REAPER action sections beyond MIDI section 32060 are not
  automatically linked to context 32060.
- Dynamic scripts that construct commands at runtime are not analyzed.
- Installed/theme-provided icons and visual rendering require manual REAPER validation.
- Old absolute script paths are reported, not rewritten.
- Some REAPER custom-action formats could require additional parsing.
- A user-supplied Chords/Scales/Arps menu and matching KeyMap were validated
  **locally**: 120/120 menu Custom Action links matched. These third-party
  artifacts are intentionally **not committed** to this repository.
- The original REAPER resource directory is never modified during the audit.

## Restoring to a clean installation

1. Install REAPER for the destination OS and architecture; run once and exit.
2. Use Time Capsule restore into a **new empty folder**, not over the active
   REAPER settings. Review `RESTORE_REPORT.json`.
3. Ensure script dependencies and appropriate ReaPack/SWS extension versions
   are present. Inspect `NeedsReview/` manually.
4. Use a copy of the new REAPER resource folder while testing any imports.
5. Confirm the MIDI right-click menu and every relevant Custom Action in
   the actual REAPER MIDI Editor before relying on the new installation.

Do not upload a private REAPER resource archive to a public GitHub repository.

## Development action graph audit

Duplicates are reported within files and across exports/live definitions. Identical
duplicates require review; conflicting records or cycles produce invalid-action-graph.
All record variants are examined, so conflicts cannot hide earlier dependencies.
Custom Action dependency tokens use the same supported ReaScript ID forms as
menu references (`_RS` + 40 hex digits or `_RS` + 4 hex digits + `_` + 40 hex digits).
A matching registration must exist in the same action section; a saved script file
alone does not satisfy a missing registration. Missing registrations are reported
in `missing_custom_actions` (the existing named-dependency list includes ReaScripts).
Malformed RS tokens and other extension commands remain unverified. Script-file
presence is checked separately, and no script is executed.
Numeric menu/action commands are unverified, not proof of missing commands.
Deep chains use iterative traversal. Detail lists are capped at 100 entries; the
report gives the full count for each issue category and marks categories whose
details were truncated.
No scripts execute, no identifiers are rewritten, and no commands are installed.
