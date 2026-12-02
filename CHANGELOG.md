# Changelog

All important changes to this project are in this file.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
The version is the version of the `cad-skills` plugin.

## [Unreleased]

## [1.4.0] - 2026-12-02

### Added

- `pcb-design` 1.3.0: Add `scripts/sym_flatten.py` to flatten derived KiCad symbols with `extends` for `lib_symbols`, with a KiCad 10.0.5 `74xx:74HC165` reference fixture.
- `pcb-design` 1.3.0: Add `pcb.py place --project DIR --table FILE` and container worker `scripts/place_footprints.py` to move, rotate and flip existing footprints behind a whole-board identity comparison.
- `pcb-design` 1.3.0: Add `references/new-board.md` after qualifying Gate G1 on a 14-part empty-board trial (derived symbol, project-local footprint and repeated sheet).

### Changed

- `pcb-design` 1.3.0: Update the scope table in `SKILL.md` for new boards and `pcbnew` writers (`place` and `route`).
- `pcb-design` 1.3.0: Document the planned KiCad 11 removal of SWIG `pcbnew` in `references/runtime.md`.

## [1.3.0] - 2026-12-02

### Added

- `pcb-design` 1.2.0: Add `pcb.py init --project DIR --supplier-profile FILE [--image REF] [--dry-run]` to make and validate the seven project records for an existing KiCad board.
- `pcb-design` 1.2.0: Document supplier profile selection, dimension drawing extraction (`pdftotext` and `pdftoppm`) and project-local libraries in `references/design-workflow.md`.
- `pcb-design` 1.2.0: Add optional `lifecycle_checked` to `part.schema.json` in `contracts/` and all skill copies. Report `part.lifecycle_warning` in `pcb.py check` for `nrnd` and `obsolete` parts. The warning does not stop readiness.

### Changed

- `pcb-design` 1.2.0: Point the missing-lock message of `pcb.py env` to `pcb.py init --project DIR`.

## [1.2.1] - 2026-12-02

### Added

- `pcb-design` 1.1.1: Document the runtime image contents in `references/runtime.md` and report `inventory` in `pcb.py env --json`.
- `pcb-design` 1.1.1: Add a CAUTION against `pcbnew.ZONE_FILLER` and the direct `kicad-cli` refill command in `references/placement-routing.md`.
- `pcb-design` 1.1.1: Write the scope limit in `SKILL.md`. This version does not support a new board from an empty schematic.

### Fixed

- `pcb-design` 1.1.1: Report `cli.input_missing` with exit 2 and no traceback when project records are absent.
- `cad-skills` plugin: Use `CLAUDE_PLUGIN_ROOT` or `pwd -L` in `session-start.sh`. The hook reports the logical plugin path.

## [1.2.0] - 2026-12-02

### Added

- Skill `pcb-test-review`. It runs automated PCB tests and design reviews. It includes ERC and DRC summaries, netlist assertions, SPICE simulation, SI and PI checks, DFT test-point checks, IPC trace current sizing, visual diffs, CI pipelines and bench tests.
- Banner and logo images in `assets/`.
- `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md` and this file.

### Changed

- Rewrite `README.md` with a banner, badges, demo images, a quick start and a table of contents.
- Move the electrical test procedures from `pcb-design` to `pcb-test-review`.

## [1.1.0] - 2026-12-01

### Added

- Electrical test procedures for PCB boards.
- Screw-hole dimensions for printed parts and tapped parts.

## [1.0.0] - 2026-11-26

First release of the Claude Code plugin and marketplace. The plugin `cad-skills` supplies all skills and a `SessionStart` hook that gives the agent the plugin path.

### Added

- Fabrication profiles for JLCPCB (two-layer and four-layer), PCBWay and OSH Park.
- A standalone KiCad rule file for each OSH Park service and each JLCPCB profile.
- A live re-check step for the supplier pages in the release checklist.
- An optional text hash in the source manifest, and a layout status in the source re-check.
- Checks of the copper weight, the board thickness and the mask color against the profile.
- Exact support for `mm`, `mil` and `in` in the supplier rules and the cutter diameters.
- A CI test that runs the subprocess steps.

### Changed

- Bind the five OSH Park pages to the saved pages.
- Use the stricter advanced and normal-process values in the PCBWay profiles.
- Keep local supplier evidence and full supplier copies out of the index and out of distribution.
- Refuse the slash form of a limit value.

### Fixed

- `review-source` now confines its `--out` path.
- `review-source` now prints one line for a bad path or record.
- Correct the vertical hole guidance in `dfam.md`.

## Before 1.0.0

### 2026-11-14 to 2026-11-25 — PCB skills

- Add the skills `pcb-design`, `pcb-fab-package` and `pcba-design` (#3).
- Add the mechanical fixture workflow, the PCBA workflow and the artifact fixtures.
- Add the local release tests: packaging, harness, isolation and artifact checks.
- Add the PCB electrical-trial example with retained logs.

### 2026-11-07 to 2026-11-13 — CAD and print skills

- Add the skills `cadquery`, `structural-analysis`, `print-prep` and `prusaslicer`.
- Add the `respeaker-nightlight` example.
- Convert all documentation, code comments and messages to ASD-STE100 Simplified Technical English (#2).
- Add CI with actions pinned to commit hashes.

[Unreleased]: https://github.com/kerryhatcher/cad-skills/compare/v1.4.0...HEAD
[1.4.0]: https://github.com/kerryhatcher/cad-skills/compare/v1.3.0...v1.4.0
[1.3.0]: https://github.com/kerryhatcher/cad-skills/compare/v1.2.1...v1.3.0
[1.2.1]: https://github.com/kerryhatcher/cad-skills/compare/v1.2.0...v1.2.1
[1.2.0]: https://github.com/kerryhatcher/cad-skills/compare/7776382...88fe5d3
[1.1.0]: https://github.com/kerryhatcher/cad-skills/commit/7776382
[1.0.0]: https://github.com/kerryhatcher/cad-skills/commit/c388cf3
