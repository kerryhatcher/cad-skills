# Contributing to cad-skills

Thank you for your help. This guide tells you how to set up, test and submit a change.
Read the [Code of Conduct](CODE_OF_CONDUCT.md) first.

## Find something to work on

- Look at the [open issues](https://github.com/kerryhatcher/cad-skills/issues).
- If you plan a large change, open an issue first. Then we can agree on the design.

## Set up

1. Install [uv](https://docs.astral.sh/uv/).
2. Clone the repository:

   ```bash
   git clone https://github.com/kerryhatcher/cad-skills
   cd cad-skills
   ```

3. Install [PrusaSlicer](https://www.prusa3d.com/page/prusaslicer_424/) 2.8 or later. This is necessary only for the `prusaslicer` tests.

Run all Python with `uv`. Each script has a [PEP 723](https://peps.python.org/pep-0723/) header. Do not use `pip install` into a system Python.

## Repository rules

- Each skill must operate alone. A skill must not use a file from a different skill.
- Write all text in ASD-STE100 Simplified Technical English (STE). This includes documentation, code comments, help text, error messages and commit messages. `AGENTS.md` gives the rules.
- Add a new technical term to `ste-glossary.yaml` before you use it in the documentation.
- Do not change code, commands, file names or quoted output to STE. Put them in code spans.

## Run the tests

Run the tests before you commit:

```bash
uv run tests/test_snippets.py          # all Python blocks in the skill documents
uv run tests/test_print_tools.py       # FEA, printability and PrusaSlicer tools
uv run tests/test_pcb_tools.py         # record contracts in contracts/
uv run tests/test_project_io.py        # project lock, confined paths and package publication
uv run tests/test_skill_packages.py    # skill checks, schema copies and snippet routing
uv run tests/test_release_packaging.py # supplier manifests, allowlist and exclusions
uv run tests/test_release_harness.py   # release matrix, isolation, budget ledger and scores
```

To run one group of snippet blocks, use `uv run tests/test_snippets.py -k recipes -v`.
To show the environment of each block, use `uv run tests/test_snippets.py --dry-run`.

If a code block cannot run without other code, put `# notest: <reason>` on its first line. A mark with no reason fails the test.

CI runs these tests each time that you push commits. See `.github/workflows/test.yml`.

### Local release checks

These commands run with no model provider:

```bash
uv run tests/test_release_packaging.py
uv run tests/test_release_harness.py
uv run tests/test_release_isolation.py
uv run tests/test_artifact_fixtures.py
uv run tests/test_artifact_expectations.py
```

These results do not show the behavior of the authenticated host route or a live provider.
Paid release evaluations are manual and are not part of CI. The lead must authorize the matrix and the provider calls first.
Keep supplier full copies out of distribution. `docs/release-licensing.md` states the distribution decisions.

## Submit a pull request

1. Make a branch from `main`.
2. Make your change. Keep each pull request to one topic.
3. Run the tests that apply to your change.
4. Write the commit message and the pull request description in STE.
5. Open the pull request. Describe what changed and why.
6. Answer the review comments. A maintainer merges the pull request when CI passes.

## Report a problem

Open an [issue](https://github.com/kerryhatcher/cad-skills/issues). Give the skill name, the command that you ran and the full error message.
To report a security problem, do not open a public issue. Read [SECURITY.md](SECURITY.md).
