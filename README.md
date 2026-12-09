<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/header-dark.svg">
    <img src="assets/header.svg" alt="cad-skills: agent skills for CAD, 3D printing and PCB work" width="100%">
  </picture>
</p>

<p align="center">
  <a href="https://github.com/kerryhatcher/cad-skills/actions/workflows/test.yml"><img src="https://github.com/kerryhatcher/cad-skills/actions/workflows/test.yml/badge.svg" alt="CI status"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="MIT license"></a>
  <img src="https://img.shields.io/badge/version-1.6.0-2563EB.svg" alt="Version 1.6.0">
  <img src="https://img.shields.io/badge/skills-9-06B6D4.svg" alt="9 skills">
  <img src="https://img.shields.io/badge/docs-ASD--STE100-1E3A5F.svg" alt="Documentation in ASD-STE100 Simplified Technical English">
</p>

**cad-skills** is a set of agent skills that lets an AI agent model, check, print and build physical parts, from CadQuery solids to KiCad boards. It works with Claude Code, Codex, Cursor, OpenCode and [many other agents](https://github.com/vercel-labs/skills/blob/main/docs/agents.md).

<p align="center">
  <img src="examples/respeaker-nightlight/out/section_iso.png" alt="Section view of a 3D-printed night light enclosure that holds a circuit board, rendered by the cadquery skill" width="48%">
  <img src="examples/respeaker-nightlight/out/fea_lid.png" alt="Finite element stress plots of the night light lid, made by the structural-analysis skill" width="48%">
</p>

<p align="center"><sub>One agent session made this night light: the model (left) and the stress check of the lid (right). The build log is in <a href="examples/respeaker-nightlight/LOG.md">examples/respeaker-nightlight</a>.</sub></p>

## 📑 Table of contents

- [Features](#-features)
- [Quick start](#-quick-start)
- [Why cad-skills](#-why-cad-skills)
- [The skills](#-the-skills)
- [Installation](#-installation)
- [Usage](#-usage)
- [Reference](#-reference)
- [Contributing](#-contributing)
- [License](#-license)
- [Acknowledgements](#-acknowledgements)

## ✨ Features

- **🧊 Code-CAD** — The agent makes parametric parts and assemblies in Python and exports STEP, STL, 3MF, DXF, SVG and glTF.
- **🔍 Self-check** — Tools measure each model and render PNG views. Thus the agent can see its own work.
- **💪 Strength check** — A linear static FEA gives safety factors for printed Prusament and Jessie materials.
- **🖨️ Print ready** — The agent compares print orientations, then slices with PrusaSlicer and no GUI.
- **🔌 PCB work** — The agent edits KiCad projects, runs tests and reviews, and makes fabrication and assembly packages.
- **📦 Python setup** — `uv run` installs Python dependencies from [PEP 723](https://peps.python.org/pep-0723/) headers. Install the external tools for each skill.
- **🎬 Product images and video** — The agent uses Blender to render still images and animations from CAD models.
- **🧩 Independent skills** — Each skill operates alone. Install the skills for your task.

## 🚀 Quick start

```bash
# 1. Add the plugin marketplace and install the skills (Claude Code)
/plugin marketplace add kerryhatcher/cad-skills
/plugin install cad-skills@cad-skills

# 2. Or install the skills into any other agent
npx skills add kerryhatcher/cad-skills

# 3. Ask your agent for a part
#    "Model a 60 mm bracket for a Prusa MK4 and check that it holds 100 N."
```

The agent loads the correct skill, runs the scripts and shows you the results.

## 💡 Why cad-skills

An agent that writes CAD code cannot see the result. A model can fail without an error message. A wall can be too thin, a part can be too large for the printer, or a board can break a fabrication rule.

These skills close the gap. Each skill gives the agent:

- A procedure to follow.
- Reference documents that the agent reads only when necessary.
- Scripts that measure the result and give a pass or fail answer.

The agent does not guess. It measures, and then it corrects the design.

## 🧰 The skills

### 3D parts and printing

| Skill | Function |
|---|---|
| [`cadquery`](skills/cadquery/SKILL.md) | Make parametric 3D CAD models in Python with [CadQuery](https://cadquery.readthedocs.io/). It includes parts, sketches, assemblies and export to STEP, STL, 3MF, DXF, SVG and glTF. Its tools examine, measure and render models. Thus the agent can make sure that its work is correct. |
| [`structural-analysis`](skills/structural-analysis/SKILL.md) | Find if a part is sufficiently strong for its task. It does a linear static FEA (gmsh and scikit-fem, quadratic tetrahedra) of CadQuery or STEP models. It calculates safety factors with data for **printed** Prusament and Jessie materials. It also examines the layer adhesion for the print orientation. It renders the boundary conditions and the stress to PNG files, and exports VTU files for ParaView. |
| [`print-prep`](skills/print-prep/SKILL.md) | Prepare a model for FDM printing. It examines the mesh and makes sure that the part is not too large for the build volume. It compares print orientations and puts them in sequence from best to worst. It also examines the wall thickness and exports the turned model as 3MF or STL. It includes design rules for FDM on the Prusa MK4. |
| [`prusaslicer`](skills/prusaslicer/SKILL.md) | Slice with PrusaSlicer, with no GUI. It uses the Prusa profiles for the MK4 and MK4S, which include Prusament and Jessie filaments. You can change the settings that give strength. It makes sure that the G-code is for the correct printer, nozzle and temperatures. It shows the time, the filament and the slicer warnings. It can read `.bgcode` files. |

For a printed part, use these four skills in this sequence:

1. **Model** the part (`cadquery`).
2. **Turn and examine** the part for printing (`print-prep`).
3. **Calculate the strength** with the same build direction (`structural-analysis`).
4. **Slice** the part (`prusaslicer`).

### Product images and video

| Skill | Function |
|---|---|
| [`cad-render`](skills/cad-render/SKILL.md) | Set up a Blender scene from CAD meshes. Render product stills and assembly animations. |

See the [render tool comparison](docs/cad-render-tools.md) and the [CanMod example](examples/canmod-render/).

### Circuit boards

| Skill | Function |
|---|---|
| [`pcb-design`](skills/pcb-design/SKILL.md) | Edit KiCad projects, compare schematic and board identities, run design checks, and measure the supported mechanical fixture. |
| [`pcb-test-review`](skills/pcb-test-review/SKILL.md) | Run automated PCB tests and design reviews: ERC and DRC summaries, netlist assertions, SPICE simulation, SI and PI, DFT test-point checks, IPC trace current sizing, visual diffs, CI pipelines and bench tests. |
| [`pcb-fab-package`](skills/pcb-fab-package/SKILL.md) | Compare fabrication outputs with a supplier profile and make a package with bound evidence. It includes OSH Park setup guidance. |
| [`pcba-design`](skills/pcba-design/SKILL.md) | Apply variants and alternate approvals, make a BOM, compare stock, and make Sierra draft artifacts and an assembly package. |

The KiCad tool operations use a local image whose identity matches the project toolchain lock.
The skill guides state the supported geometry, source setup, commands and qualification limits.
A package with status `unqualified` does not establish supplier acceptance or a physical test result.

## 📦 Installation

### Claude Code plugin

This repository is a Claude Code plugin marketplace. The plugin `cad-skills` includes all the skills.

```
/plugin marketplace add kerryhatcher/cad-skills
/plugin install cad-skills@cad-skills
```

The plugin has a `SessionStart` hook. The hook tells the agent the path of the plugin.
Thus the agent can resolve the script paths, such as `skills/cadquery/scripts/inspect_model.py`, in the skill documents.
The plugin is in `plugins/cad-skills`. Its `skills` link points to the `skills` directory of the repository.

### Other agents

```bash
# this project (select the agents in a menu)
npx skills add kerryhatcher/cad-skills

# one skill, one agent, for all projects
npx skills add kerryhatcher/cad-skills --skill cadquery -a claude-code -g

# show the contents of the repository
npx skills add kerryhatcher/cad-skills --list
```

### Requirements

| Tool | Minimum version | Necessary for |
|---|---|---|
| [uv](https://docs.astral.sh/uv/) | Latest | All skills. It downloads CadQuery when necessary. |
| Node.js | 22.20 | The `skills` CLI only. |
| [PrusaSlicer](https://www.prusa3d.com/page/prusaslicer_424/) | 2.8 | The `prusaslicer` skill only. On Linux: `flatpak install flathub com.prusa3d.PrusaSlicer`. |
| [Blender](https://www.blender.org/download/) | 5.2 LTS | The `cad-render` skill. |
| [FFmpeg](https://ffmpeg.org/download.html) | With `libx264` | MP4 output from the `cad-render` skill. |

## 🛠️ Usage

### From a model to a print

```bash
# 1. orientation and printability (shows the build direction for the FEA)
uv run skills/print-prep/scripts/printability.py bracket.py --load-axis z --png out/orient.png -o out/bracket.3mf
# 2. can the part hold 100 N in this orientation?
uv run skills/structural-analysis/scripts/fea.py bracket.py --material jessie-petg \
    --fix "face:7" --force "face:5=0,0,-100" --build-dir y --sf-target 3 --png out/fea.png
# 3. slice for an MK4 with settings for strength
uv run skills/prusaslicer/scripts/slice.py slice out/bracket.3mf --printer MK4 \
    --filament "Jessie PETG" --perimeters 5 --infill 40% -o out/bracket.bgcode
```

### Examine a CadQuery model

The scripts run on all computers with `uv run`:

```bash
uv run skills/cadquery/scripts/inspect_model.py my_part.py --png out/preview.png --views -o out/my_part.step
uv run skills/cadquery/scripts/cq_api.py Workplane.cboreHole
```

`inspect_model.py` does these tasks:

- It shows if the model is correct. It also shows the number of solids, the bounding box, the volume and the center of mass.
- It changes top-level parameters (`--set width=50`).
- It finds interference in an assembly (`--interference`).
- It exports to all supported formats (`-o`).
- It renders PNG views (iso, front, top, right) with no screen. An agent that can read images can examine these views.

<details>
<summary><b>Contents of the <code>cadquery</code> skill</b></summary>

```
skills/cadquery/
├── SKILL.md                    # procedure, mental model, quick reference, frequent mistakes
├── references/                 # the agent reads these when necessary
│   ├── workplane.md            # fluent API: workplanes, 2D, 3D operations, patterns, tags
│   ├── selectors.md            # selection of faces, edges and vertices
│   ├── sketch.md               # cq.Sketch: profiles from faces, edges or constraints
│   ├── assemblies.md           # Assembly, Location, constraints, colors
│   ├── free-func.md            # cadquery.func, Shape API, Vector/Plane/Location
│   ├── import-export.md        # formats, units, mesh tolerance, imports
│   ├── recipes.md              # 12 tested examples
│   ├── design-guidelines.md    # general rules for FDM, CNC, laser and sheet metal
│   └── troubleshooting.md      # error message → cause → repair
├── scripts/
│   ├── inspect_model.py        # build, validate, measure, export and render PNG views
│   └── cq_api.py               # signatures and docstrings of the installed CadQuery
└── templates/
    ├── part.py                 # start file for a parametric part (PEP 723)
    └── assembly.py             # start file for a parametric assembly (PEP 723)
```

</details>

## 📚 Reference

| Item | Location |
|---|---|
| Skill procedures | `skills/<name>/SKILL.md` |
| Detailed guides | `skills/<name>/references/` |
| Record contracts for PCB tools | [`contracts/`](contracts/) |
| Complete worked examples | [`examples/`](examples/) |
| Release and licensing decisions | [`docs/release-licensing.md`](docs/release-licensing.md) |
| Writing rules for all text | [`AGENTS.md`](AGENTS.md) and [`ste-glossary.yaml`](ste-glossary.yaml) |

Supplier pages and documents remain local evidence. Distribution excludes their full copies.
See [the licensing record](docs/release-licensing.md) for third-party content and distribution decisions.

## 🤝 Contributing

We welcome contributions. Read [CONTRIBUTING.md](CONTRIBUTING.md) for the development setup, the tests and the pull request process.
Follow the [Code of Conduct](CODE_OF_CONDUCT.md). To report a security problem, read [SECURITY.md](SECURITY.md).

Run the tests before you commit:

```bash
uv run tests/test_snippets.py
uv run tests/test_print_tools.py
```

CI runs all test scripts each time that you push commits (`.github/workflows/test.yml`).

All documentation, code comments, help text and commit messages use ASD-STE100 Simplified Technical English (STE). `AGENTS.md` gives the rules and examples.

## 📄 License

[MIT](LICENSE) © Kerry Hatcher

## 🙏 Acknowledgements

- [CadQuery](https://cadquery.readthedocs.io/) and [OCCT](https://dev.opencascade.org/) for the code-CAD kernel.
- [gmsh](https://gmsh.info/) and [scikit-fem](https://scikit-fem.readthedocs.io/) for the finite element tools.
- [PrusaSlicer](https://www.prusa3d.com/page/prusaslicer_424/) and Prusa Research for the printer profiles.
- [KiCad](https://www.kicad.org/) for the PCB tools.
- [uv](https://docs.astral.sh/uv/) for reproducible scripts.
- [skills.sh](https://skills.sh) for the skill installer.
- [ASD-STE100](https://www.asd-ste100.org/) for the Simplified Technical English standard.
