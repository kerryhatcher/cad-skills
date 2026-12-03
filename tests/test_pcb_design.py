# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml==6.0.3", "jsonschema==4.26.0"]
# ///
"""Focused tests for the pcb-design skill. They run the real tools in the runtime image.

  uv run tests/test_pcb_design.py           # all tests
  uv run tests/test_pcb_design.py waiver    # only tests with 'waiver' in their name

The tests need podman and the image localhost/cad-skills-pcb:b7 (skills/pcb-design/runtime/BUILD.md).
They copy the template and fixtures into a temporary directory. They never write to the repository.
"""

from __future__ import annotations

import filecmp
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/pcb-design"
TEMPLATE = SKILL / "templates/rc-bare-board"
FIX = ROOT / "tests/fixtures/pcb-design"
PCB = ["uv", "run", str(SKILL / "scripts/pcb.py")]
COPIES = ["validate.py", "project_io.py", "identity.py", "sexp.py"]


def run_pcb(project: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(PCB + list(args) + ["--project", str(project)], capture_output=True, text=True, cwd=SKILL)


def fresh_project(tmp: Path, name: str = "p") -> Path:
    project = tmp / name
    shutil.copytree(TEMPLATE, project)
    return project


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def result_of(project: Path, op: str) -> dict:
    return json.loads((project / "out/reports" / f"{op}.result.json").read_text())


def test_contract_copies_match_their_sources_byte_for_byte() -> None:
    assert filecmp.cmp(ROOT / "contracts/README.md", SKILL / "contracts/README.md", shallow=False)
    for source in sorted((ROOT / "contracts/schemas").iterdir()):
        assert filecmp.cmp(source, SKILL / "contracts/schemas" / source.name, shallow=False), source.name


def test_gui_preflight_refuses_an_unmeasured_image_id() -> None:
    pcb = load_pcb_module()
    real = set(pcb.GUI_IMAGE_IDS)
    pcb.GUI_IMAGE_IDS.clear()
    try:
        try:
            pcb.gui_preflight(pcb.DEFAULT_IMAGE)
            raise AssertionError("an unmeasured image must be refused")
        except pcb.Refusal as err:
            assert err.code == "update.adapter_unavailable" and "image" in str(err)
    finally:
        pcb.GUI_IMAGE_IDS.update(real)


def test_copies_are_unchanged() -> None:
    for name in COPIES:
        source = ROOT / ("examples/pcb-trial/scripts" if name in ("identity.py", "sexp.py") else "contracts") / name
        assert filecmp.cmp(source, SKILL / "scripts" / name, shallow=False), f"{name} differs from its source"
    schemas = sorted(p.name for p in (ROOT / "contracts/schemas").iterdir())
    assert schemas == sorted(p.name for p in (SKILL / "contracts/schemas").iterdir())


def test_template_records_validate() -> None:
    proc = subprocess.run(["uv", "run", "--no-project", "--no-config", str(SKILL / "scripts/validate.py"),
                           "--schemas", str(SKILL / "contracts/schemas"), "--project", str(TEMPLATE)],
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_env_matches_lock() -> None:
    proc = subprocess.run(PCB + ["env", "--project", str(TEMPLATE), "--json"], capture_output=True, text=True, cwd=SKILL)
    assert proc.returncode == 0, proc.stderr
    report = json.loads(proc.stdout)
    assert report["lock_matches_image"] is True
    assert report["tools"]["kicad-cli"]["version"] == "10.0.5"


def test_clean_template_passes_all_checks() -> None:
    with tempfile.TemporaryDirectory(prefix="pcb-design-") as tmp:
        project = fresh_project(Path(tmp))
        for op in ("erc", "drc", "sim"):
            proc = run_pcb(project, op)
            assert proc.returncode == 0, f"{op}: {proc.stdout}{proc.stderr}"
        proc = run_pcb(project, "export")
        assert proc.returncode == 0, proc.stdout + proc.stderr
        assert "failed 0" in proc.stdout
        assert run_pcb(project, "check").returncode == 0


def test_stale_result_after_schematic_edit() -> None:
    with tempfile.TemporaryDirectory(prefix="pcb-design-") as tmp:
        project = fresh_project(Path(tmp))
        assert run_pcb(project, "erc").returncode == 0
        sch = project / "kicad/board.kicad_sch"
        sch.write_text(sch.read_text().replace('"10k"', '"22k"', 1))
        proc = run_pcb(project, "check", "--for", "erc")
        assert proc.returncode == 1 and "report.stale" in proc.stderr


def test_sim_assertion_fails_outside_tolerance() -> None:
    with tempfile.TemporaryDirectory(prefix="pcb-design-") as tmp:
        project = fresh_project(Path(tmp))
        path = project / "simulations/assertions.json"
        data = json.loads(path.read_text())
        data[0]["expected"] = 2.5
        path.write_text(json.dumps(data))
        proc = run_pcb(project, "sim")
        assert proc.returncode == 1 and "fail" in proc.stdout


def test_sim_malformed_duplicate_pair_is_exit_1() -> None:
    with tempfile.TemporaryDirectory(prefix="pcb-design-") as tmp:
        project = fresh_project(Path(tmp))
        path = project / "simulations/assertions.json"
        data = json.loads(path.read_text())
        path.write_text(json.dumps(data + data))
        assert run_pcb(project, "sim").returncode == 1


def test_waiver_unwaived_then_waived_then_stale() -> None:
    with tempfile.TemporaryDirectory(prefix="pcb-design-") as tmp:
        project = fresh_project(Path(tmp))
        shutil.copyfile(FIX / "defective.kicad_sch", project / "kicad/board.kicad_sch")
        proc = run_pcb(project, "erc")
        assert proc.returncode == 1, proc.stdout
        unwaived = result_of(project, "erc")["unwaived"]
        assert len(unwaived) == 3 and all(f["reason"] == "unwaived" for f in unwaived)
        pcb_sha = sha(project / "kicad/board.kicad_pcb")
        sch_sha = sha(project / "kicad/board.kicad_sch")
        waivers = [{"id": f"W{i}", "kind": "erc", "rule": f["rule"], "objects": f["objects"], "reason": "Test.",
                    "reviewer": "Test reviewer", "revision": "A", "board_sha256": pcb_sha, "schematic_sha256": sch_sha}
                   for i, f in enumerate(unwaived, 1)]
        (project / "manufacturing/waivers.yaml").write_text(
            yaml.safe_dump({"schema_id": "cad-skills/waivers", "schema_version": "1.0", "waivers": waivers}, sort_keys=False))
        proc = run_pcb(project, "erc")
        assert proc.returncode == 0 and result_of(project, "erc")["status"] == "pass_with_waivers"
        for w in waivers:
            w["revision"] = "B"
        (project / "manufacturing/waivers.yaml").write_text(
            yaml.safe_dump({"schema_id": "cad-skills/waivers", "schema_version": "1.0", "waivers": waivers}, sort_keys=False))
        proc = run_pcb(project, "erc")
        assert proc.returncode == 1
        assert all(f["reason"] == "waiver.stale" for f in result_of(project, "erc")["unwaived"])


def test_waiver_superset_does_not_apply() -> None:
    with tempfile.TemporaryDirectory(prefix="pcb-design-") as tmp:
        project = fresh_project(Path(tmp))
        shutil.copyfile(FIX / "defective.kicad_sch", project / "kicad/board.kicad_sch")
        assert run_pcb(project, "erc").returncode == 1
        first = result_of(project, "erc")["unwaived"][0]
        waiver = {"id": "W1", "kind": "erc", "rule": first["rule"],
                  "objects": first["objects"] + ["00000000-0000-0000-0000-000000000001"],
                  "reason": "Test.", "reviewer": "Test reviewer", "revision": "A",
                  "board_sha256": sha(project / "kicad/board.kicad_pcb"),
                  "schematic_sha256": sha(project / "kicad/board.kicad_sch")}
        (project / "manufacturing/waivers.yaml").write_text(
            yaml.safe_dump({"schema_id": "cad-skills/waivers", "schema_version": "1.0", "waivers": [waiver]}, sort_keys=False))
        assert run_pcb(project, "erc").returncode == 1
        result = result_of(project, "erc")
        assert result["status"] == "fail" and not result["waived"]
        assert any(f["rule"] == "waiver.unused" for f in result["unwaived"])


def test_refill_matches_accepted_board_and_rebinds_interface() -> None:
    with tempfile.TemporaryDirectory(prefix="pcb-design-") as tmp:
        project = fresh_project(Path(tmp))
        shutil.copyfile(FIX / "unfilled.kicad_pcb", project / "kicad/board.kicad_pcb")
        iface_path = project / "mechanical/board-interface.json"
        iface = json.loads(iface_path.read_text())
        iface["board_sha256"] = sha(project / "kicad/board.kicad_pcb")
        iface_path.write_text(json.dumps(iface, indent=2))
        assert run_pcb(project, "drc", "--refill-zones").returncode == 0
        accepted = ROOT / "examples/pcb-trial/results/final_r2/trial.kicad_pcb"
        assert filecmp.cmp(project / "kicad/board.kicad_pcb", accepted, shallow=False)
        assert any(p.name.endswith(".kicad_pcb") for p in (project / "out/history/boards").iterdir())
        proc = run_pcb(project, "interface", "--apply", "--expect", str(project / "out/reports/refill.expect.json"))
        assert proc.returncode == 0, proc.stdout + proc.stderr
        assert json.loads(iface_path.read_text())["board_sha256"] == sha(project / "kicad/board.kicad_pcb")
        # An interface edit that the rebinding did not see (a height limit) makes the automatic result stale.
        iface = json.loads(iface_path.read_text())
        iface["height_limits"]["top_mm"] = iface["height_limits"]["top_mm"] + 1
        iface_path.write_text(json.dumps(iface, indent=2))
        proc = run_pcb(project, "check", "--for", "ready")
        assert proc.returncode == 1 and interface_finding(proc.stderr), proc.stderr


def test_review_with_string_examined_is_not_a_review() -> None:
    with tempfile.TemporaryDirectory(prefix="pcb-design-") as tmp:
        project = fresh_project(Path(tmp))
        review = project / "mechanical/interface-review.json"
        record = json.loads(review.read_text())
        record["examined"] = "/outline"
        review.write_text(json.dumps(record, indent=2))
        proc = run_pcb(project, "check", "--for", "ready")
        assert proc.returncode == 1 and interface_finding(proc.stderr), proc.stderr


def test_interface_refuses_without_recorded_expectation() -> None:
    with tempfile.TemporaryDirectory(prefix="pcb-design-") as tmp:
        project = fresh_project(Path(tmp))
        iface_path = project / "mechanical/board-interface.json"
        iface = json.loads(iface_path.read_text())
        iface["board_sha256"] = "0" * 64
        iface_path.write_text(json.dumps(iface, indent=2))
        expect = project / "expect.json"
        expect.write_text('{"differences": []}')
        proc = run_pcb(project, "interface", "--apply", "--expect", str(expect))
        assert proc.returncode == 1 and "interface.prior_missing" in proc.stderr


def test_binding_result_mismatch_after_interruption() -> None:
    with tempfile.TemporaryDirectory(prefix="pcb-design-") as tmp:
        project = fresh_project(Path(tmp))
        assert run_pcb(project, "erc").returncode == 0
        old_result = (project / "out/reports/erc.result.json").read_bytes()
        sch = project / "kicad/board.kicad_sch"
        sch.write_text(sch.read_text().replace('"10k"', '"22k"', 1))
        assert run_pcb(project, "erc").returncode == 0
        (project / "out/reports/erc.result.json").write_bytes(old_result)
        proc = run_pcb(project, "check", "--for", "erc")
        assert proc.returncode == 1 and "binding_mismatch" in proc.stderr


def test_export_refuses_unsupported_contract() -> None:
    with tempfile.TemporaryDirectory(prefix="pcb-design-") as tmp:
        project = fresh_project(Path(tmp))
        for op in ("erc", "drc", "sim"):
            assert run_pcb(project, op).returncode == 0
        path = project / "manufacturing/export.yaml"
        data = yaml.safe_load(path.read_text())
        data["x2"] = True
        path.write_text(json.dumps(data))
        # The export contract is part of every input closure, so the checks run again first.
        for op in ("erc", "drc", "sim"):
            assert run_pcb(project, op).returncode == 0
        proc = run_pcb(project, "export")
        assert proc.returncode == 2 and "export.unsupported_setting" in proc.stderr


def test_export_destination_exists_is_exit_2() -> None:
    with tempfile.TemporaryDirectory(prefix="pcb-design-") as tmp:
        project = fresh_project(Path(tmp))
        for op in ("erc", "drc", "sim"):
            assert run_pcb(project, op).returncode == 0
        (project / "exists").mkdir()
        proc = run_pcb(project, "export", "--dest", "exists")
        assert proc.returncode == 2 and "export.destination_exists" in proc.stderr


def test_settings_mismatch_and_apply() -> None:
    with tempfile.TemporaryDirectory(prefix="pcb-design-") as tmp:
        project = fresh_project(Path(tmp))
        board = project / "kicad/board.kicad_pcb"
        board.write_text(board.read_text().replace("(drillshape 0)", "(drillshape 1)"))
        assert run_pcb(project, "settings").returncode == 1
        assert run_pcb(project, "settings", "--apply").returncode == 0
        assert run_pcb(project, "settings").returncode == 0


def test_manual_update_and_gui_refusal() -> None:
    with tempfile.TemporaryDirectory(prefix="pcb-design-") as tmp:
        project = fresh_project(Path(tmp))
        assert run_pcb(project, "update", "--adapter", "gui").returncode == 2
        proc = run_pcb(project, "update", "--adapter", "manual")
        assert proc.returncode == 2 and "update.manual_required" in proc.stderr
        assert (project / "out/handoff/manual.json").is_file()


def stage_r2_edit(project: Path) -> None:
    """Change R2 in the schematic only, as an agent does before a GUI update."""
    sch = project / "kicad/board.kicad_sch"
    text = sch.read_text()
    i = text.index('(property "Reference" "R2"')
    j = text.index('"Value" "10k"', i)
    sch.write_text(text[:j] + '"Value" "20k"' + text[j + len('"Value" "10k"'):])


def r2_expectation(project: Path, after: str = "20k") -> str:
    path = project / "expect/r2-value.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps({"differences": [{"op": "changed", "class": "footprint", "ident": "R2",
                                                 "field": "value", "before": "10k", "after": after}]}))
    return "expect/r2-value.json"


def test_gui_update_requires_expectation() -> None:
    with tempfile.TemporaryDirectory(prefix="pcb-design-") as tmp:
        project = fresh_project(Path(tmp))
        proc = run_pcb(project, "update", "--adapter", "gui")
        assert proc.returncode == 2 and "update.expectation_missing" in proc.stderr


def test_gui_update_identity_mismatch_publishes_nothing() -> None:
    with tempfile.TemporaryDirectory(prefix="pcb-design-") as tmp:
        project = fresh_project(Path(tmp))
        before = sha(project / "kicad/board.kicad_pcb")
        stage_r2_edit(project)
        expect = r2_expectation(project, after="22k")
        proc = run_pcb(project, "update", "--adapter", "gui", "--expect", expect)
        assert proc.returncode == 1 and "update.identity_mismatch" in proc.stderr, proc.stdout + proc.stderr
        assert sha(project / "kicad/board.kicad_pcb") == before
        assert not (project / "out/reports/update.result.json").exists()


def test_gui_update_integration_then_rebind_and_ready() -> None:
    """The real KiCad GUI in Xvfb updates R2 from the schematic. The identity reader and the parity check decide."""
    with tempfile.TemporaryDirectory(prefix="pcb-design-") as tmp:
        project = fresh_project(Path(tmp))
        stage_r2_edit(project)
        expect = r2_expectation(project)
        proc = run_pcb(project, "update", "--adapter", "gui", "--expect", expect)
        assert proc.returncode == 0, proc.stdout + proc.stderr
        result = json.loads((project / "out/reports/update.result.json").read_text())
        assert result["status"] == "pass" and result["state"] == "ready", result
        assert '"Value" "20k"' in (project / "kicad/board.kicad_pcb").read_text()
        assert run_pcb(project, "interface", "--apply", "--expect", str(project / "out/reports/update.expect.json")).returncode == 0
        for op in ("erc", "drc", "sim"):
            assert run_pcb(project, op).returncode == 0, op
        assert run_pcb(project, "export").returncode == 0
        assert run_pcb(project, "check", "--for", "ready").returncode == 0


def load_pcb_module():
    """Import the controller module from the skill (its dependencies come from the test environment)."""
    import importlib.util
    scripts = str(SKILL / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    spec = importlib.util.spec_from_file_location("pcb_controller", SKILL / "scripts/pcb.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_native_prerequisites_are_per_operation(monkeypatch=None) -> None:
    """A missing ngspice blocks only the simulation. ERC does not need it (section 4 and section 5)."""
    pcb = load_pcb_module()
    real_which = pcb.shutil.which
    # Only ngspice is missing here. The other tools are simulated as present.
    pcb.shutil.which = lambda name: None if name == "ngspice" else ("/bin/true" if name == "kicad-cli" else real_which(name))
    try:
        pcb.native_check("erc")  # must not raise
        try:
            pcb.native_check("sim")
            raise AssertionError("sim must need ngspice")
        except pcb.Refusal as err:
            assert err.code == "runtime.native_unavailable" and "ngspice" in str(err)
    finally:
        pcb.shutil.which = real_which


def test_staged_bytes_bind_the_closure() -> None:
    """The closure holds the hashes of the bytes written to staging. A later live edit is then detectable."""
    pcb = load_pcb_module()
    with tempfile.TemporaryDirectory(prefix="pcb-design-") as tmp:
        project = fresh_project(Path(tmp))
        stage, closure = pcb.stage_snapshot(project, "erc")
        staged = stage / "kicad/board.kicad_sch"
        assert sha(staged) == closure["kicad/board.kicad_sch"]
        sch = project / "kicad/board.kicad_sch"
        sch.write_text(sch.read_text().replace('"10k"', '"22k"', 1))
        assert sha(staged) == closure["kicad/board.kicad_sch"], "staging must not follow the live edit"
        assert pcb.current_closure(project, "erc") != closure, "the live edit must be detected before publication"


def test_runtime_refusals_on_host() -> None:
    """--runtime native needs the tools on this host (none here), and it conflicts with a container lock."""
    assert run_pcb(TEMPLATE, "env", "--runtime", "native").returncode == 2
    assert run_pcb(TEMPLATE, "erc", "--runtime", "native").returncode == 2


def test_native_route_inside_runtime_image() -> None:
    """The native controller branch runs inside the existing runtime image with a native lock.

    The host has no KiCad, so the controller runs inside the image. The validator dependencies come from a read-only
    directory that uv installs offline. This tests the branch. It does not test a native host installation.
    """
    with tempfile.TemporaryDirectory(prefix="pcb-design-") as tmp:
        root = Path(tmp)
        project = fresh_project(root)
        lock = json.loads((project / "toolchain.lock.json").read_text())
        lock["execution"] = "native"
        lock.pop("container", None)
        (project / "toolchain.lock.json").write_text(json.dumps(lock, indent=2))
        deps = root / "pydeps"
        subprocess.run(["uv", "pip", "install", "--offline", "--python", "3.13", "--target", str(deps),
                        "jsonschema==4.26.0", "pyyaml==6.0.3"], check=True, capture_output=True)

        def inside(*args: str) -> subprocess.CompletedProcess:
            return subprocess.run(["podman", "run", "--rm", "--pull=never", "--network", "none",
                                   "--security-opt", "label=disable", "-v", f"{project}:/proj",
                                   "-v", f"{SKILL}:/skill:ro", "-v", f"{deps}:/pydeps:ro", "-e", "PYTHONPATH=/pydeps",
                                   "-w", "/proj", "localhost/cad-skills-pcb:b7", "/usr/bin/python3",
                                   "/skill/scripts/pcb.py", *args, "--project", "/proj"],
                                  capture_output=True, text=True)

        for op in ("erc", "drc", "sim"):
            proc = inside(op)
            assert proc.returncode == 0, f"{op}: {proc.stdout}{proc.stderr}"
        lock["tools"]["kicad"]["version"] = "10.0.4"
        (project / "toolchain.lock.json").write_text(json.dumps(lock, indent=2))
        proc = inside("erc")
        assert proc.returncode == 2 and "runtime.version_mismatch" in proc.stderr, proc.stderr
        lock["tools"]["kicad"]["version"] = "10.0.5"
        (project / "toolchain.lock.json").write_text(json.dumps(lock, indent=2))
        assert inside("export").returncode == 0
        assert inside("check").returncode == 0
        result = json.loads((project / "out/reports/erc.binding.json").read_text())
        assert result["runtime"]["execution"] == "native"


def gui_namespace(project: Path, expect: str = "expect/r2-value.json"):
    import argparse
    return argparse.Namespace(project=str(project), adapter="gui", expect=expect, relink="off", replace="off",
                              delete="off", image=None, runtime="auto")


def run_gui_with_summary(summary_text: str, options: dict | None = None, kicad_exit: dict | None = None) -> int:
    """Run cmd_update_gui with a crafted driver summary. The preflight is bypassed on purpose: this tests the
    summary validation, not the image."""
    import io
    import contextlib
    pcb = load_pcb_module()
    real_run = pcb.subprocess.run
    real_pre = pcb.gui_preflight
    real_image = pcb.container_image
    real_tools = pcb.measure_tools

    class Done:
        returncode = 0
        stdout = summary_text
        stderr = ""

    def fake_run(argv, *a, **kw):
        if "gui_update.py" in " ".join(argv):
            return Done()
        return real_run(argv, *a, **kw)

    with tempfile.TemporaryDirectory(prefix="pcb-design-") as tmp:
        project = fresh_project(Path(tmp))
        stage_r2_edit(project)
        expect = r2_expectation(project)
        pcb.subprocess.run = fake_run
        pcb.gui_preflight = lambda image: None
        pcb.container_image = lambda *a, **kw: pcb.DEFAULT_IMAGE
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                try:
                    return pcb.cmd_update_gui(gui_namespace(project, expect), project)
                except pcb.Refusal as err:
                    return {"update.summary_malformed": 3, "update.kicad_exit": 3, "update.option_mismatch": 3,
                            "update.gui_failed": 3}.get(err.code, err.status)
        finally:
            pcb.subprocess.run = real_run
            pcb.gui_preflight = real_pre
            pcb.container_image = real_image


def good_summary(**changes) -> str:
    summary = {"kicad_exit": {"state": "exited", "code": 0},
               "options_measured": {"relink": {"after": False}, "replace": {"after": False}, "delete": {"after": False}}}
    summary.update(changes)
    return json.dumps(summary)


def test_gui_summary_absent_or_malformed_is_refused() -> None:
    assert run_gui_with_summary("") == 3
    assert run_gui_with_summary("not json") == 3
    assert run_gui_with_summary(json.dumps({"kicad_exit": {"state": "exited", "code": 0}})) == 3


def test_gui_forced_stop_and_nonzero_exit_are_refused() -> None:
    forced = good_summary(kicad_exit={"state": "stopped by the script after 15 s", "code": -15})
    assert run_gui_with_summary(forced) == 3
    nonzero = good_summary(kicad_exit={"state": "exited", "code": 1})
    assert run_gui_with_summary(nonzero) == 3


def test_gui_option_mismatch_is_refused() -> None:
    wrong = good_summary(options_measured={"relink": {"after": False}, "replace": {"after": True},
                                           "delete": {"after": False}})
    assert run_gui_with_summary(wrong) == 3


def test_slot_drill_is_refused_by_the_worker_with_a_named_object() -> None:
    proc = subprocess.run(["podman", "run", "--rm", "--pull=never", "--network", "none", "--security-opt", "label=disable",
                           "-v", f"{SKILL}/scripts:/worker:ro", "-v", f"{FIX}:/work:ro", "-w", "/work",
                           "localhost/cad-skills-pcb:b7", "uv", "run", "--no-project", "--no-config", "--offline",
                           "--python", "/usr/bin/python3", "python", "/worker/board_inventory.py", "/work/slot.kicad_pcb"],
                          capture_output=True, text=True)
    assert proc.returncode == 2, proc.stderr
    record = json.loads(proc.stdout)
    assert record["unsupported"] and "slot or oval drill" in record["unsupported"][0]["reason"]


def test_check_export_detects_missing_and_changed_files() -> None:
    with tempfile.TemporaryDirectory(prefix="pcb-design-") as tmp:
        project = fresh_project(Path(tmp))
        for op in ("erc", "drc", "sim"):
            assert run_pcb(project, op).returncode == 0
        assert run_pcb(project, "export").returncode == 0
        assert run_pcb(project, "check", "--for", "export").returncode == 0
        published = json.loads((project / "out/reports/export.result.json").read_text())["published"]
        gerber = project / published / "board-F_Cu.gbr"
        saved = gerber.read_bytes()
        gerber.unlink()
        proc = run_pcb(project, "check", "--for", "export")
        assert proc.returncode == 1 and "export.file_missing" in proc.stderr, proc.stderr
        gerber.write_bytes(saved + b"\n")
        proc = run_pcb(project, "check", "--for", "export")
        assert proc.returncode == 1 and "export.file_changed" in proc.stderr, proc.stderr


def test_external_library_is_refused_and_nested_library_is_in_the_closure() -> None:
    with tempfile.TemporaryDirectory(prefix="pcb-design-") as tmp:
        project = fresh_project(Path(tmp))
        table = project / "kicad/fp-lib-table"
        original = table.read_text()
        table.write_text(original.rstrip().rstrip(")") + '\t(lib (name "Outside")(type "KiCad")(uri "/home/someone/lib.pretty")(options "")(descr ""))\n)\n')
        proc = run_pcb(project, "erc")
        assert proc.returncode == 2 and "pcb.external_library" in proc.stderr, proc.stderr
        table.write_text(original.rstrip().rstrip(")") + '\t(lib (name "Local")(type "KiCad")(uri "${KIPRJMOD}/local/nested/x.pretty")(options "")(descr ""))\n)\n')
        nested = project / "kicad/local/nested/x.pretty"
        nested.mkdir(parents=True)
        (nested / "part.kicad_mod").write_text("(footprint \"part\")\n")
        assert run_pcb(project, "erc").returncode == 0
        (nested / "part.kicad_mod").write_text("(footprint \"part\" (descr changed))\n")
        proc = run_pcb(project, "check", "--for", "erc")
        assert proc.returncode == 1 and "report.stale" in proc.stderr, proc.stderr


def test_export_declares_inner_and_bottom_copper_for_four_and_six_layers() -> None:
    """Real KiCad boards with inner copper (Pi F1). The FileFunction of each copper file follows the stackup."""
    import re
    for count in (4, 6):
        with tempfile.TemporaryDirectory(prefix="pcb-design-") as tmp:
            project = fresh_project(Path(tmp))
            shutil.copyfile(FIX / f"stack{count}.kicad_pcb", project / "kicad/board.kicad_pcb")
            contract = yaml.safe_load((project / "manufacturing/export.yaml").read_text())
            inner = [f"In{k}.Cu" for k in range(1, count - 1)]
            layers = [l for l in contract["layers"] if l["role"] != "copper_bottom"]
            layers += [{"role": "copper_inner", "kicad_layer": n, "suffix": "-" + n.replace(".", "_") + ".gbr"} for n in inner]
            layers += [{"role": "copper_bottom", "kicad_layer": "B.Cu", "suffix": "-B_Cu.gbr"}]
            contract["layers"] = layers
            (project / "manufacturing/export.yaml").write_text(json.dumps(contract))
            for op in ("erc", "drc", "sim"):
                assert run_pcb(project, op).returncode == 0, (count, op)
            proc = run_pcb(project, "export")
            assert proc.returncode == 0, proc.stdout + proc.stderr
            folder = project / json.loads((project / "out/reports/export.result.json").read_text())["published"]
            first_inner = (folder / "board-In1_Cu.gbr").read_text()
            assert re.search(r"TF\.FileFunction,Copper,L2,Inr\*", first_inner), "inner layer 1 must be L2 Inr"
            bottom = (folder / "board-B_Cu.gbr").read_text()
            assert re.search(rf"TF\.FileFunction,Copper,L{count},Bot\*", bottom), f"bottom must be L{count} Bot"


def interface_finding(stderr: str) -> bool:
    """True when the output names an interface readiness code (not the file name board-interface.json)."""
    return re.search(r"interface\.(review|geometry|evidence|expectation|prior)_", stderr) is not None


def change_interface(project: Path, **changes) -> None:
    path = project / "mechanical/board-interface.json"
    data = json.loads(path.read_text())
    for key, value in changes.items():
        data[key] = value
    path.write_text(json.dumps(data, indent=2))


def record_review_cli(project: Path, *examined: str) -> subprocess.CompletedProcess:
    args = ["interface", "--record-review", "--reviewer", "Test reviewer"]
    for pointer in examined:
        args += ["--examined", pointer]
    return run_pcb(project, *args)


def test_manual_review_without_prior_needs_all_top_level_keys() -> None:
    with tempfile.TemporaryDirectory(prefix="pcb-design-") as tmp:
        project = fresh_project(Path(tmp))
        (project / "mechanical/interface-review.json").unlink()
        change_interface(project, thickness_mm=1.7)
        proc = record_review_cli(project, "/thickness_mm")
        assert proc.returncode == 1 and "interface.review_invalid" in proc.stderr, proc.stderr


def test_manual_review_must_cover_changed_pointers_of_the_preserved_prior() -> None:
    with tempfile.TemporaryDirectory(prefix="pcb-design-") as tmp:
        project = fresh_project(Path(tmp))
        change_interface(project, thickness_mm=1.7, height_limits={"top_mm": 11, "bottom_mm": 2})
        proc = record_review_cli(project, "/thickness_mm")
        assert proc.returncode == 1 and "/height_limits/top_mm" in proc.stderr, proc.stderr


def test_manual_review_with_full_coverage_passes_and_names_the_prior() -> None:
    with tempfile.TemporaryDirectory(prefix="pcb-design-") as tmp:
        project = fresh_project(Path(tmp))
        change_interface(project, height_limits={"top_mm": 11, "bottom_mm": 2})
        assert record_review_cli(project, "/height_limits/top_mm").returncode == 0
        record = json.loads((project / "mechanical/interface-review.json").read_text())
        assert record["prior_interface_sha256"] == sha_text(TEMPLATE / "mechanical/board-interface.json"), record
        assert (project / "out/history/interfaces" / f"{record['prior_interface_sha256']}.json").is_file()
        proc = run_pcb(project, "check", "--for", "ready")
        assert not interface_finding(proc.stderr), proc.stderr


def sha_text(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_review_with_missing_or_altered_prior_interface_fails_readiness() -> None:
    with tempfile.TemporaryDirectory(prefix="pcb-design-") as tmp:
        project = fresh_project(Path(tmp))
        change_interface(project, height_limits={"top_mm": 11, "bottom_mm": 2})
        assert record_review_cli(project, "/height_limits/top_mm").returncode == 0
        prior = json.loads((project / "mechanical/interface-review.json").read_text())["prior_interface_sha256"]
        # The record of the review names the interface it reviewed. Alter that preserved prior: readiness must fail.
        history = project / "out/history/interfaces" / f"{prior}.json"
        history.write_text(history.read_text() + " ")
        proc = run_pcb(project, "check", "--for", "ready")
        assert proc.returncode == 1 and interface_finding(proc.stderr), proc.stderr


def test_automatic_evidence_checks_board_and_expectation_bytes() -> None:
    with tempfile.TemporaryDirectory(prefix="pcb-design-") as tmp:
        project = fresh_project(Path(tmp))
        shutil.copyfile(FIX / "unfilled.kicad_pcb", project / "kicad/board.kicad_pcb")
        iface_path = project / "mechanical/board-interface.json"
        iface = json.loads(iface_path.read_text())
        iface["board_sha256"] = sha(project / "kicad/board.kicad_pcb")
        iface_path.write_text(json.dumps(iface, indent=2))
        assert run_pcb(project, "drc", "--refill-zones").returncode == 0
        assert run_pcb(project, "interface", "--apply", "--expect", str(project / "out/reports/refill.expect.json")).returncode == 0
        assert not interface_finding(run_pcb(project, "check", "--for", "ready").stderr)
        prior = next((project / "out/history/boards").glob("*.kicad_pcb"))
        saved = prior.read_bytes()
        prior.write_bytes(saved + b"\n")
        proc = run_pcb(project, "check", "--for", "ready")
        assert proc.returncode == 1 and interface_finding(proc.stderr), proc.stderr
        prior.write_bytes(saved)
        expect = project / "out/reports/refill.expect.json"
        expect.write_text(expect.read_text() + " ")
        proc = run_pcb(project, "check", "--for", "ready")
        assert proc.returncode == 1 and interface_finding(proc.stderr), proc.stderr


def test_residual_staging_directory_is_a_finding_and_an_empty_parent_is_not() -> None:
    with tempfile.TemporaryDirectory(prefix="pcb-design-") as tmp:
        project = fresh_project(Path(tmp))
        staging = project / "out/staging"
        (staging / "erc-leftover").mkdir(parents=True)
        proc = run_pcb(project, "check", "--for", "erc")
        assert proc.returncode == 1 and "staging.residual" in proc.stderr, proc.stderr
        shutil.rmtree(staging / "erc-leftover")
        proc = run_pcb(project, "check", "--for", "erc")
        assert "staging" not in proc.stderr, proc.stderr


def test_malformed_assertions_exit_1_without_traceback() -> None:
    with tempfile.TemporaryDirectory(prefix="pcb-design-") as tmp:
        project = fresh_project(Path(tmp))
        path = project / "simulations/assertions.json"
        good = path.read_text()
        cases = {
            "duplicate": '[{"circuit":"rc.cir","measurement":"vtau","expected":2.086,"tolerance":0.02086,'
                         '"tolerance":0.5}]',
            "newline": good.replace('"vtau"', '"vtau\\n"'),
            "excessive": good.replace("2.086", "1" + "0" * 400),
        }
        for name, text in cases.items():
            path.write_text(text)
            proc = run_pcb(project, "sim")
            assert proc.returncode == 1 and "assertion.malformed" in proc.stderr, (name, proc.stderr)
            assert "Traceback" not in proc.stderr, name


def test_malformed_interface_evidence_is_not_ready() -> None:
    with tempfile.TemporaryDirectory(prefix="pcb-design-") as tmp:
        project = fresh_project(Path(tmp))
        review = project / "mechanical/interface-review.json"
        text = review.read_text()
        review.write_text(text.replace('"reviewer": "template-author"', '"reviewer": "a", "reviewer": "b"'))
        proc = run_pcb(project, "check", "--for", "ready")
        assert proc.returncode == 1 and "Traceback" not in proc.stderr, proc.stderr
        assert interface_finding(proc.stderr)
        record = json.loads(text)
        record["prior_interface_sha256"] = "ABC"
        review.write_text(json.dumps(record))
        proc = run_pcb(project, "check", "--for", "ready")
        assert proc.returncode == 1 and interface_finding(proc.stderr) and "Traceback" not in proc.stderr, proc.stderr


def test_native_probes_are_per_operation_and_never_traceback() -> None:
    """erc does not probe ngspice. sim does not probe kicad-cli. A missing tool is exit 2, not a traceback."""
    import subprocess as sp
    pcb = load_pcb_module()
    lock = json.loads((TEMPLATE / "toolchain.lock.json").read_text())
    calls: list[str] = []
    real_run = pcb.subprocess.run

    def fake_run(argv, *args, **kwargs):
        calls.append(argv[0])
        if argv[0] == "sh":  # the ngspice probe; ngspice is absent in this case
            raise FileNotFoundError("sh")
        if argv[0] == "kicad-cli":
            return sp.CompletedProcess(argv, 0, "10.0.5\n", "")
        return sp.CompletedProcess(argv, 0, "10.0.5-probe\n", "")

    pcb.subprocess.run = fake_run
    try:
        pcb.native_versions_ok(lock, "erc")
        assert "sh" not in calls and "kicad-cli" in calls, calls
        calls.clear()
        try:
            pcb.native_versions_ok(lock, "sim")
            raise AssertionError("sim without ngspice must be refused")
        except pcb.Refusal as err:
            assert err.code == "runtime.native_unavailable" and err.status == 2, (err.code, err.status)
        assert "kicad-cli" not in calls, calls
        calls.clear()
        measured = pcb.measure_tools(None, tools=("ngspice",))
        assert measured["ngspice"]["exit"] == 127 and measured["ngspice"]["version"] is None, measured
    finally:
        pcb.subprocess.run = real_run


def test_gitignore_exception_is_template_history_only() -> None:
    """The template interface history is tracked. Other out/ files stay ignored (two-level exception check)."""
    required = next((SKILL / "templates/rc-bare-board/out/history/interfaces").glob("*.json"))
    rel = required.relative_to(ROOT).as_posix()
    unrelated = [
        "skills/pcb-design/templates/rc-bare-board/out/history/interfaces/notes.txt",
        "skills/pcb-design/templates/rc-bare-board/out/history/interfaces/sub/y.json",
        "skills/pcb-design/templates/rc-bare-board/out/history/boards/x.kicad_pcb",
        "skills/pcb-design/templates/rc-bare-board/out/reports/a.json",
        "out/history/interfaces/h.json",
        "examples/pcb-trial/out/history/interfaces/h.json",
    ]

    def ignored(path: str) -> int:
        return subprocess.run(["git", "-C", str(ROOT), "check-ignore", "-q", path], capture_output=True).returncode

    assert ignored(rel) == 1, f"{rel} must not be ignored"
    for path in unrelated:
        assert ignored(path) == 0, f"{path} must stay ignored"


def test_commands_without_records_report_finding_without_traceback() -> None:
    """Each command on an empty directory or a kicad-only directory reports a finding code and no traceback."""
    finding_re = re.compile(r"(?m)^[a-z][a-z0-9_]*\.[a-z][a-z0-9_]*:")
    commands = [
        ("env",),
        ("env", "--json"),
        ("check",),
        ("erc",),
        ("drc",),
        ("sim",),
        ("settings",),
        ("export",),
        ("interface",),
        ("update", "--adapter", "manual"),
        ("update", "--adapter", "gui"),
    ]
    with tempfile.TemporaryDirectory(prefix="pcb-design-") as tmp:
        root = Path(tmp)
        empty = root / "empty"
        empty.mkdir()
        kicad_only = root / "kicad_only"
        (kicad_only / "kicad").mkdir(parents=True)
        kicad_with_board = root / "kicad_with_board"
        shutil.copytree(TEMPLATE / "kicad", kicad_with_board / "kicad")
        for label, project in (("empty", empty), ("kicad_only", kicad_only), ("kicad_with_board", kicad_with_board)):
            check_exit = run_pcb(project, "check").returncode
            env_json = run_pcb(project, "env", "--json")
            assert env_json.returncode == check_exit == 2, (label, env_json.returncode, check_exit)
            assert "cli.input_missing" in env_json.stderr and "toolchain.lock.json" in env_json.stderr, env_json.stderr
            report = json.loads(env_json.stdout)
            assert report["status"] == "records_missing", report
            for argv in commands:
                proc = run_pcb(project, *argv)
                combined = proc.stdout + proc.stderr
                assert "Traceback" not in combined, (label, argv, combined)
                if label == "kicad_with_board" and argv == ("settings",):
                    assert proc.returncode == 0, (label, argv, combined)
                    continue
                assert proc.returncode != 0, (label, argv, combined)
                assert finding_re.search(proc.stderr) is not None, (label, argv, proc.stderr)


def test_session_start_hook_reports_logical_plugin_path() -> None:
    """The SessionStart hook uses CLAUDE_PLUGIN_ROOT when set, or the logical link path."""
    import os
    hook_real = ROOT / "plugins/cad-skills"
    with tempfile.TemporaryDirectory(prefix="pcb-hook.") as tmp:
        link_plugin = Path(tmp) / "linked.plugin"
        link_plugin.symlink_to(hook_real, target_is_directory=True)
        link_hook = link_plugin / "hooks/session-start.sh"
        physical = str(hook_real.resolve())
        base_env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PLUGIN_ROOT"}
        cases = [
            ("without_var", str(link_hook), base_env),
            ("with_var", str(hook_real / "hooks/session-start.sh"), {**base_env, "CLAUDE_PLUGIN_ROOT": str(link_plugin)}),
        ]
        for label, script, env in cases:
            proc = subprocess.run(["bash", script], capture_output=True, text=True, env=env)
            assert proc.returncode == 0, (label, proc.stderr)
            payload = json.loads(proc.stdout)
            context = payload["hookSpecificOutput"]["additionalContext"]
            assert str(link_plugin) in context, (label, context)
            assert physical not in context, (label, context)
            match = re.search(r"installed at (.+?)\. The skill documents", context)
            assert match is not None, context
            reported = Path(match.group(1))
            assert reported == link_plugin, (label, reported, link_plugin)
            help_proc = subprocess.run(["uv", "run", str(reported / "skills/pcb-design/scripts/pcb.py"), "--help"],
                                       capture_output=True, text=True)
            assert help_proc.returncode == 0, (label, help_proc.stderr)


        # A tab or form feed in CLAUDE_PLUGIN_ROOT still produces JSON.
        for suffix in ("linked\tplugin", "linked\fplugin"):
            ctrl_dir = Path(tmp) / suffix
            ctrl_dir.symlink_to(hook_real, target_is_directory=True)
            ctrl_proc = subprocess.run(["bash", str(hook_real / "hooks/session-start.sh")], capture_output=True, text=True,
                                       env={**base_env, "CLAUDE_PLUGIN_ROOT": str(ctrl_dir)})
            assert ctrl_proc.returncode == 0, (suffix, ctrl_proc.stderr)
            ctrl_ctx = json.loads(ctrl_proc.stdout)["hookSpecificOutput"]["additionalContext"]
            assert str(ctrl_dir) in ctrl_ctx, (suffix, ctrl_ctx)
        # If uv cannot start Python, the hook falls through to jq or python3 and still outputs JSON.
        fb_proc = subprocess.run(["bash", str(hook_real / "hooks/session-start.sh")], capture_output=True, text=True,
                                 env={**base_env, "CLAUDE_PLUGIN_ROOT": str(link_plugin),
                                      "UV_PYTHON": "/nonexistent/cad-review-python"})
        assert fb_proc.returncode == 0, fb_proc.stderr
        fb_ctx = json.loads(fb_proc.stdout)["hookSpecificOutput"]["additionalContext"]
        assert str(link_plugin) in fb_ctx, fb_ctx


def test_runtime_inventory_matches_env_json() -> None:
    """The measured inventory in env --json matches the lists in references/runtime.md."""
    pcb = load_pcb_module()
    # A timeout in measure_inventory returns None and raises no traceback.
    real_run = pcb.subprocess.run

    def timeout_run(argv, *a, **kw):
        raise subprocess.TimeoutExpired(argv, 300)

    pcb.subprocess.run = timeout_run
    try:
        assert pcb.measure_inventory(pcb.DEFAULT_IMAGE) is None
    finally:
        pcb.subprocess.run = real_run

    if pcb.image_id(pcb.DEFAULT_IMAGE) is None:
        print("  skip test_runtime_inventory_matches_env_json (image absent)")
        return
    proc = subprocess.run(PCB + ["env", "--image", pcb.DEFAULT_IMAGE, "--json"], capture_output=True, text=True, cwd=SKILL)
    assert proc.returncode == 0, proc.stderr
    report = json.loads(proc.stdout)
    inv = report["inventory"]
    assert isinstance(inv, dict), report
    doc = (SKILL / "references/runtime.md").read_text(encoding="utf-8")
    assert "Do not install a package at run time. A probe with `uv run --with` is a package installation." in doc

    def section(heading: str) -> str:
        start = doc.index(f"### {heading}\n")
        rest = doc[start + len(f"### {heading}\n"):]
        end = re.search(r"(?m)^##+ ", rest)
        return rest[:end.start()] if end else rest

    doc_execs = re.findall(r"(?m)^- `([^`]+)`", section("Executables"))
    doc_imports = re.findall(r"(?m)^- `([^`]+)`", section("Python imports"))
    dist_block = re.search(r"```text\n(.*?)\n```", section("Python distributions"), re.S)
    assert dist_block is not None
    doc_dists = [line.strip() for line in dist_block.group(1).splitlines() if line.strip()]
    doc_absent = re.findall(r"(?m)^- `([^`]+)`", section("Absent items"))
    assert inv["executables"] == doc_execs, (inv["executables"], doc_execs)
    assert inv["python_imports"] == doc_imports, (inv["python_imports"], doc_imports)
    assert inv["python_distributions"] == doc_dists, (inv["python_distributions"], doc_dists)
    assert inv["absent"] == doc_absent, (inv["absent"], doc_absent)
    assert report["tools"]["freerouting"]["version"] == "2.6.0", report["tools"]


def test_drc_refill_clears_hole_and_edge_clearance() -> None:
    """drc --refill-zones repairs a zone that covers an NPTH hole and touches the board edge."""
    pcb = load_pcb_module()
    if pcb.image_id(pcb.DEFAULT_IMAGE) is None:
        print("  skip test_drc_refill_clears_hole_and_edge_clearance (image absent)")
        return
    with tempfile.TemporaryDirectory(prefix="pcb-zone-") as tmp:
        project = fresh_project(Path(tmp))
        board_path = project / "kicad/board.kicad_pcb"
        text = board_path.read_text(encoding="utf-8")
        # Expand the zone outline to touch the board edge and replace its fill with a rectangle over the NPTH holes.
        bad_poly = "(xy 100 100) (xy 140 100) (xy 140 125) (xy 100 125)"
        text = text.replace("(xy 101 101) (xy 139 101) (xy 139 124) (xy 101 124)", bad_poly, 1)
        start = text.index("(filled_polygon")
        end = text.index("\n\t)\n\t(embedded_fonts", start)
        bad_fill = f'(filled_polygon\n\t\t\t(layer "B.Cu")\n\t\t\t(pts\n\t\t\t\t{bad_poly}\n\t\t\t)\n\t\t)'
        board_path.write_text(text[:start] + bad_fill + text[end:], encoding="utf-8")
        before = run_pcb(project, "drc")
        assert before.returncode == 1, before.stdout + before.stderr
        before_rules = {f["rule"] for f in result_of(project, "drc")["unwaived"]}
        assert "hole_clearance" in before_rules, before_rules
        assert "copper_edge_clearance" in before_rules, before_rules
        after = run_pcb(project, "drc", "--refill-zones")
        assert after.returncode == 0, after.stdout + after.stderr
        after_rules = {f["rule"] for f in result_of(project, "drc")["findings"]}
        assert "hole_clearance" not in after_rules, after_rules
        assert "copper_edge_clearance" not in after_rules, after_rules


def test_init_creates_valid_records_and_protects_existing() -> None:
    """pcb.py init creates validated records for a kicad-only project, never overwrites them, and keeps KiCad bytes."""
    pcb = load_pcb_module()
    oshpark = ROOT / "skills/pcb-fab-package/supplier/profiles/oshpark-two-layer.yaml"
    with tempfile.TemporaryDirectory(prefix="pcb-init-") as tmp:
        root = Path(tmp)
        # Wrong KiCad file names are refused without renaming.
        wrong = root / "wrong"
        (wrong / "kicad").mkdir(parents=True)
        (wrong / "kicad/hid.kicad_pro").write_text("{}\n")
        (wrong / "kicad/hid.kicad_sch").write_text("(kicad_sch)\n")
        (wrong / "kicad/hid.kicad_pcb").write_text("(kicad_pcb)\n")
        bad_names = run_pcb(wrong, "init", "--supplier-profile", str(oshpark))
        assert bad_names.returncode == 2 and "init.kicad_names" in bad_names.stderr, bad_names.stderr
        assert "kicad/board.kicad_pro" in bad_names.stderr
        assert (wrong / "kicad/hid.kicad_pro").is_file() and not (wrong / "kicad/board.kicad_pro").exists()

        # A directory named board.kicad_pro is refused even with --dry-run.
        dir_pro = root / "dir-pro"
        (dir_pro / "kicad/board.kicad_pro").mkdir(parents=True)
        (dir_pro / "kicad/board.kicad_sch").write_text("(kicad_sch)\n")
        (dir_pro / "kicad/board.kicad_pcb").write_text("(kicad_pcb)\n")
        bad_dir = run_pcb(dir_pro, "init", "--supplier-profile", str(oshpark), "--dry-run")
        assert bad_dir.returncode == 2 and "init.kicad_missing" in bad_dir.stderr, bad_dir.stderr

        # Copy kicad/ and add a project-local library and rules file (HID-like layout with no simulations/).
        project = root / "hid-layout"
        shutil.copytree(TEMPLATE / "kicad", project / "kicad")
        local_fp = project / "kicad/local.pretty"
        local_fp.mkdir()
        (local_fp / "pad.kicad_mod").write_text('(footprint "pad")\n', encoding="utf-8")
        shutil.copyfile(ROOT / "skills/pcb-fab-package/supplier/rules/oshpark-two-layer.kicad_dru",
                        project / "kicad/board.kicad_dru")
        before_kicad = {p.relative_to(project).as_posix(): sha(p) for p in sorted((project / "kicad").rglob("*")) if p.is_file()}

        # env reports the init recovery command with --supplier-profile when records are absent.
        env_missing = run_pcb(project, "env")
        assert env_missing.returncode == 2 and "--supplier-profile FILE" in env_missing.stderr, env_missing.stderr

        # --dry-run prints the target files and writes nothing.
        dry = run_pcb(project, "init", "--supplier-profile", str(oshpark), "--dry-run")
        assert dry.returncode == 0, dry.stdout + dry.stderr
        assert "toolchain.lock.json" in dry.stdout and "board.yaml" in dry.stdout
        assert not (project / "board.yaml").exists() and not (project / "toolchain.lock.json").exists()

        if pcb.image_id(pcb.DEFAULT_IMAGE) is None:
            print("  skip image portion of test_init_creates_valid_records_and_protects_existing (image absent)")
            return

        # Real init with OSH Park profile.
        init_proc = run_pcb(project, "init", "--supplier-profile", str(oshpark))
        assert init_proc.returncode == 0, init_proc.stdout + init_proc.stderr
        after_kicad = {p.relative_to(project).as_posix(): sha(p) for p in sorted((project / "kicad").rglob("*")) if p.is_file()}
        assert after_kicad == before_kicad

        # validate.py passes on the generated project.
        val = subprocess.run(["uv", "run", "--no-project", "--no-config", str(SKILL / "scripts/validate.py"),
                              "--schemas", str(SKILL / "contracts/schemas"), "--project", str(project)],
                             capture_output=True, text=True)
        assert val.returncode == 0, val.stdout + val.stderr

        # env, check, erc and drc run with no cli.input_missing finding; check stays exit 1 before review.
        for op in ("env", "erc", "drc"):
            proc = run_pcb(project, op)
            assert proc.returncode == 0, (op, proc.stdout + proc.stderr)
            assert "cli.input_missing" not in proc.stderr, (op, proc.stderr)
        chk = run_pcb(project, "check", "--for", "ready")
        assert chk.returncode == 1 and "cli.input_missing" not in chk.stderr, chk.stderr

        # A second init exits 2 and changes no file.
        snapshot_before = {p.relative_to(project).as_posix(): sha(p) for p in sorted(project.rglob("*")) if p.is_file()}
        second = run_pcb(project, "init", "--supplier-profile", str(oshpark))
        assert second.returncode == 2 and "init.records_exist" in second.stderr, second.stderr
        snapshot_after = {p.relative_to(project).as_posix(): sha(p) for p in sorted(project.rglob("*")) if p.is_file()}
        assert snapshot_after == snapshot_before


def test_init_refuses_tampered_supplier_profile() -> None:
    """init --supplier-profile refuses a profile with one changed limit with profile.hash_mismatch."""
    oshpark = ROOT / "skills/pcb-fab-package/supplier/profiles/oshpark-two-layer.yaml"
    with tempfile.TemporaryDirectory(prefix="pcb-init-bad-") as tmp:
        root = Path(tmp)
        project = root / "p"
        shutil.copytree(TEMPLATE / "kicad", project / "kicad")
        profile = yaml.safe_load(oshpark.read_text(encoding="utf-8"))
        profile["limits"]["min_trace"]["value"] = 99
        tampered = root / "tampered.yaml"
        tampered.write_text(yaml.safe_dump(profile, sort_keys=False), encoding="utf-8")
        proc = run_pcb(project, "init", "--supplier-profile", str(tampered))
        assert proc.returncode == 1 and "profile.hash_mismatch" in proc.stderr, proc.stdout + proc.stderr
        assert not (project / "board.yaml").exists() and not (project / "manufacturing").exists()


def test_part_lifecycle_warning_does_not_block_readiness() -> None:
    """A part record with lifecycle nrnd or obsolete gives a warning finding and does not block readiness."""
    pcb = load_pcb_module()
    if pcb.image_id(pcb.DEFAULT_IMAGE) is None:
        print("  skip test_part_lifecycle_warning_does_not_block_readiness (image absent)")
        return
    with tempfile.TemporaryDirectory(prefix="pcb-lifecycle-") as tmp:
        project = fresh_project(Path(tmp))
        for op in ("erc", "drc", "sim"):
            assert run_pcb(project, op).returncode == 0, op
        part_path = project / "components/part.yaml"
        part = yaml.safe_load(part_path.read_text(encoding="utf-8"))
        for state in ("nrnd", "obsolete"):
            part["lifecycle"] = state
            part["lifecycle_checked"] = "2026-12-02"
            part_path.write_text(yaml.safe_dump(part, sort_keys=False), encoding="utf-8")
            proc = run_pcb(project, "check", "--for", "ready")
            assert proc.returncode == 0, (state, proc.stdout + proc.stderr)
            assert "part.lifecycle_warning" in proc.stderr and state in proc.stderr, (state, proc.stderr)


def test_init_arc_extents_and_post_replace_rollback() -> None:
    """inspect_board_sexp measures true arc extrema and cmd_init rolls back files on PostReplaceError."""
    pcb = load_pcb_module()
    # Semicircle arc centered at (10, 10) with radius 10 from (0, 10) through (10, 20) to (20, 10),
    # plus a rotated arc whose mid point is not at the x-maximum: center (0,0), r=10, start (0,-10), mid (7.071068,7.071068), end (0,10).
    arc_board = """(kicad_pcb
      (general (thickness 1.6))
      (layers (0 "F.Cu" signal) (2 "B.Cu" signal))
      (gr_line (start 0 -10) (end 0 10) (layer "Edge.Cuts"))
      (gr_arc (start 0 -10) (mid 7.071068 7.071068) (end 0 10) (layer "Edge.Cuts"))
    )"""
    info = pcb.inspect_board_sexp(arc_board)
    assert abs(info["width_mm"] - 10.0) < 0.01, info
    assert abs(info["height_mm"] - 20.0) < 0.01, info

    # Simulate PostReplaceError on a later write with stubbed runtime probes: rollback removes all files and new dirs.
    oshpark = ROOT / "skills/pcb-fab-package/supplier/profiles/oshpark-two-layer.yaml"
    with tempfile.TemporaryDirectory(prefix="pcb-init-rollback-") as tmp:
        project = Path(tmp) / "p"
        shutil.copytree(TEMPLATE / "kicad", project / "kicad")
        real_write = pcb.write_bytes
        real_img_id = pcb.image_id
        real_tools = pcb.measure_tools
        real_pyv = pcb.measure_python_version
        calls = 0

        def fail_on_last_write(proj, rel, data):
            nonlocal calls
            calls += 1
            real_write(proj, rel, data)
            if calls == len(pcb.INIT_FILES):
                assert (proj / "manufacturing").is_dir() and (proj / "mechanical").is_dir()
                raise pcb.PIO.PostReplaceError("simulated sync failure")

        pcb.write_bytes = fail_on_last_write
        pcb.image_id = lambda ref: "a" * 64
        pcb.measure_tools = lambda img, tools=None: {
            "kicad-cli": {"exit": 0, "version": "10.0.5"},
            "ngspice": {"exit": 0, "version": "ngspice-44.2"},
        }
        pcb.measure_python_version = lambda img: "3.13.5"
        try:
            import argparse
            ns = argparse.Namespace(project=str(project), supplier_profile=str(oshpark), image=None, dry_run=False)
            try:
                pcb.cmd_init(ns)
                raise AssertionError("cmd_init must propagate PostReplaceError")
            except pcb.PIO.PostReplaceError:
                pass
            for rel in pcb.INIT_FILES:
                assert not (project / rel).exists(), f"rolled-back file remains: {rel}"
            assert not (project / "manufacturing").exists(), "new manufacturing/ directory remains"
            assert not (project / "mechanical").exists(), "new mechanical/ directory remains"
        finally:
            pcb.write_bytes = real_write
            pcb.image_id = real_img_id
            pcb.measure_tools = real_tools
            pcb.measure_python_version = real_pyv


def test_sym_flatten_reference_and_edge_cases() -> None:
    """sym_flatten.py flattens derived symbols, matches KiCad 10.0.5 74HC165, and refuses cycles or missing parents."""
    sys.path.insert(0, str(SKILL / "scripts"))
    import sexp
    import sym_flatten

    ref_sch = ROOT / "tests/fixtures/sym-flatten/74hc165-reference.kicad_sch"
    ref_tree = sexp.parse(ref_sch.read_text(encoding="utf-8"))
    ref_sym = sexp.child(sexp.child(ref_tree, "lib_symbols"), "symbol")
    assert ref_sym is not None and str(ref_sym[1]) == "74xx:74HC165"

    # Synthetic multi-unit 3-level inheritance chain with property override, parent-only property and child-only property.
    synthetic_lib = """(kicad_symbol_lib
	(version 20241209)
	(generator "test")
	(symbol "DualBase"
		(exclude_from_sim no)
		(in_bom yes)
		(on_board yes)
		(property "Reference" "U" (at 0 0 0) (effects (font (size 1.27 1.27))))
		(property "Value" "DualBase" (at 0 -2 0) (effects (font (size 1.27 1.27))))
		(property "ParentOnly" "keep-me" (at 0 0 0) (effects (font (size 1.27 1.27))))
		(symbol "DualBase_0_1"
			(rectangle (start -5 5) (end 5 -5))
		)
		(symbol "DualBase_1_1"
			(pin input line (at -7.62 0 0) (length 2.54) (name "A1") (number "1"))
		)
		(symbol "DualBase_2_1"
			(pin input line (at -7.62 0 0) (length 2.54) (name "A2") (number "2"))
		)
		(embedded_fonts no)
	)
	(symbol "DualMid"
		(extends "DualBase")
		(property "Value" "DualMid" (at 0 -2 0) (effects (font (size 1.27 1.27))))
		(property "MidOnly" "from-mid" (at 0 0 0) (effects (font (size 1.27 1.27))))
	)
	(symbol "DualChild"
		(extends "DualMid")
		(property "Value" "DualChild" (at 0 -2 0) (effects (font (size 1.27 1.27))))
		(property "ChildOnly" "from-child" (at 0 0 0) (effects (font (size 1.27 1.27))))
	)
	(symbol "Orphan"
		(extends "MissingParent")
		(property "Value" "Orphan" (at 0 0 0))
	)
	(symbol "LoopA"
		(extends "LoopB")
		(property "Value" "LoopA" (at 0 0 0))
	)
	(symbol "LoopB"
		(extends "LoopA")
		(property "Value" "LoopB" (at 0 0 0))
	)
)
"""
    flat_child = sexp.parse(sym_flatten.flatten_symbol(synthetic_lib, "DualChild", nickname="MyLib"))
    assert str(flat_child[1]) == "MyLib:DualChild"
    assert sexp.child(flat_child, "extends") is None
    props = {str(p[1]): str(p[2]) for p in sexp.children(flat_child, "property")}
    assert props == {
        "Reference": "U",
        "Value": "DualChild",
        "ParentOnly": "keep-me",
        "MidOnly": "from-mid",
        "ChildOnly": "from-child",
    }, props
    unit_names = [str(u[1]) for u in sexp.children(flat_child, "symbol")]
    assert unit_names == ["DualChild_0_1", "DualChild_1_1", "DualChild_2_1"], unit_names

    # CLI checks for missing parent, cycle, missing symbol and missing file.
    with tempfile.TemporaryDirectory(prefix="sym-flat-") as tmp:
        lib_file = Path(tmp) / "test.kicad_sym"
        lib_file.write_text(synthetic_lib, encoding="utf-8")
        cli = ["uv", "run", str(SKILL / "scripts/sym_flatten.py")]
        for sym_name, want_code in (("Orphan", "sym.parent_missing"), ("LoopA", "sym.extends_cycle"),
                                    ("NoSuch", "sym.not_found")):
            proc = subprocess.run(cli + ["--lib", str(lib_file), "--symbol", sym_name],
                                  capture_output=True, text=True)
            assert proc.returncode == 1 and want_code in proc.stderr, (sym_name, proc.returncode, proc.stderr)
        miss_file = subprocess.run(cli + ["--lib", str(Path(tmp) / "absent.kicad_sym"), "--symbol", "DualChild"],
                                   capture_output=True, text=True)
        assert miss_file.returncode == 2 and "cli.input_missing" in miss_file.stderr, miss_file.stderr

        # Compare against real KiCad 10.0.5 74xx.kicad_sym when the b6 image is present.
        pcb = load_pcb_module()
        if pcb.image_id(pcb.DEFAULT_IMAGE) is not None:
            cat = subprocess.run(["podman", "run", "--rm", "--pull=never", "--network", "none",
                                  pcb.DEFAULT_IMAGE, "cat", "/usr/share/kicad/symbols/74xx.kicad_sym"],
                                 capture_output=True, text=True, check=True)
            stock_lib = Path(tmp) / "74xx.kicad_sym"
            stock_lib.write_text(cat.stdout, encoding="utf-8")
            proc = subprocess.run(cli + ["--lib", str(stock_lib), "--symbol", "74HC165", "--nickname", "74xx"],
                                  capture_output=True, text=True)
            assert proc.returncode == 0, proc.stderr
            assert sexp.parse(proc.stdout) == ref_sym, "flattened 74HC165 differs from KiCad 10.0.5 reference"


def test_place_moves_rotates_flips_and_preserves_parity() -> None:
    """pcb.py place moves, rotates and flips footprints, handles repeated sheets, refuses bad refs, and is idempotent."""
    pcb = load_pcb_module()
    # Unit check: verify_place_diffs refuses an unlisted footprint or pad-net change.
    snap_a = pcb.IDN.snapshot_text((TEMPLATE / "kicad/board.kicad_pcb").read_text(encoding="utf-8"))
    snap_b = json.loads(json.dumps(snap_a))
    for fp in snap_b["footprints"].values():
        if fp["reference"] == "R2":
            fp["at"] = [120, 120, 0]
    try:
        pcb.verify_place_diffs(snap_a, snap_b, [{"ref": "R1", "x": 115.0, "y": 106.0, "rotation": 0.0, "side": "top"}])
        raise AssertionError("an unlisted footprint change must be refused")
    except pcb.Refusal as err:
        assert err.code == "place.unexpected_change" and err.status == 1

    # Unit check: verify_place_board refuses board setup, pad shape/drill/layer and arbitrary pad-position edits.
    tpl_pcb = (TEMPLATE / "kicad/board.kicad_pcb").read_text(encoding="utf-8")
    r1_row = [{"ref": "R1", "x": 115.0, "y": 106.0, "rotation": 0.0, "side": "top"}]
    pcb.verify_place_board(tpl_pcb, tpl_pcb, r1_row)
    for label, mutated in (
        ("setup", tpl_pcb.replace("(drillshape 0)", "(drillshape 1)", 1)),
        ("pad_shape", tpl_pcb.replace('(pad "1" smd roundrect', '(pad "1" smd rect', 1)),
        ("pad_pos", tpl_pcb.replace("(at -0.825 0)", "(at -0.999 0)", 1)),
    ):
        try:
            pcb.verify_place_board(tpl_pcb, mutated, r1_row)
            raise AssertionError(f"verify_place_board must refuse {label} mutation")
        except pcb.Refusal as err:
            assert err.code == "place.unexpected_change" and err.status == 1, (label, err.code, err.status)

    # Missing table file, unhashable YAML key, huge int overflow and duplicate table reference fail before container launch.
    with tempfile.TemporaryDirectory(prefix="pcb-place-") as tmp:
        root = Path(tmp)
        project = fresh_project(root)
        miss_tbl = run_pcb(project, "place", "--table", str(root / "no-such.yaml"))
        assert miss_tbl.returncode == 2 and "cli.input_missing" in miss_tbl.stderr, miss_tbl.stderr

        bad_key_tbl = root / "bad-key.yaml"
        bad_key_tbl.write_text("- [a, b]: 1\n", encoding="utf-8")
        bad_key_proc = run_pcb(project, "place", "--table", str(bad_key_tbl))
        assert bad_key_proc.returncode == 2 and "place.table_invalid" in bad_key_proc.stderr, bad_key_proc.stderr
        assert "Traceback" not in bad_key_proc.stderr

        huge_int_tbl = root / "huge-int.yaml"
        huge_int_tbl.write_text(f"- ref: R1\n  x: {'9' * 400}\n  y: 106\n  rotation: 0\n  side: top\n", encoding="utf-8")
        huge_proc = run_pcb(project, "place", "--table", str(huge_int_tbl))
        assert huge_proc.returncode == 2 and "place.table_invalid" in huge_proc.stderr, huge_proc.stderr
        assert "Traceback" not in huge_proc.stderr

        over_limit_tbl = root / "over-limit-int.yaml"
        over_limit_tbl.write_text(f"- ref: R1\n  x: {'9' * 5001}\n  y: 106\n  rotation: 0\n  side: top\n",
                                  encoding="utf-8")
        over_proc = run_pcb(project, "place", "--table", str(over_limit_tbl))
        assert over_proc.returncode == 2 and "place.table_invalid" in over_proc.stderr, over_proc.stderr
        assert "Traceback" not in over_proc.stderr

        dup_tbl = root / "dup.yaml"
        dup_tbl.write_text(yaml.safe_dump([
            {"ref": "R1", "x": 115, "y": 110, "rotation": 0, "side": "top"},
            {"ref": "R1", "x": 116, "y": 110, "rotation": 0, "side": "top"},
        ]), encoding="utf-8")
        dup_proc = run_pcb(project, "place", "--table", str(dup_tbl))
        assert dup_proc.returncode == 2 and "place.duplicate_ref" in dup_proc.stderr, dup_proc.stderr

        if pcb.image_id(pcb.DEFAULT_IMAGE) is None:
            print("  skip image portion of test_place_moves_rotates_flips_and_preserves_parity (image absent)")
            return

        # Missing reference on board is refused with no byte change.
        before_bytes = (project / "kicad/board.kicad_pcb").read_bytes()
        missing_ref_tbl = root / "missing.yaml"
        missing_ref_tbl.write_text(yaml.safe_dump([
            {"ref": "NO_SUCH_REF", "x": 110, "y": 110, "rotation": 0, "side": "top"},
        ]), encoding="utf-8")
        miss_proc = run_pcb(project, "place", "--table", str(missing_ref_tbl))
        assert miss_proc.returncode == 2 and "place.ref_missing" in miss_proc.stderr, miss_proc.stderr
        assert (project / "kicad/board.kicad_pcb").read_bytes() == before_bytes

        # Duplicate reference on board is refused with place.duplicate_ref.
        dup_board_proj = fresh_project(root, name="dup-board")
        b_path = dup_board_proj / "kicad/board.kicad_pcb"
        b_path.write_text(b_path.read_text(encoding="utf-8").replace('(property "Reference" "R2"', '(property "Reference" "R1"', 1),
                          encoding="utf-8")
        one_tbl = root / "one.yaml"
        one_tbl.write_text(yaml.safe_dump([{"ref": "R1", "x": 115, "y": 110, "rotation": 0, "side": "top"}]), encoding="utf-8")
        dup_b_proc = run_pcb(dup_board_proj, "place", "--table", str(one_tbl))
        assert dup_b_proc.returncode == 2 and "place.duplicate_ref" in dup_b_proc.stderr, dup_b_proc.stderr

        # Move + rotate R1 (90 deg, top) and flip C1 (180 deg, bottom).
        table = root / "place.yaml"
        table.write_text(yaml.safe_dump([
            {"ref": "R1", "x": 116.5, "y": 107.5, "rotation": 90, "side": "top"},
            {"ref": "C1", "x": 126.0, "y": 119.0, "rotation": 180, "side": "bottom"},
        ]), encoding="utf-8")
        p1 = run_pcb(project, "place", "--table", str(table))
        assert p1.returncode == 0, p1.stdout + p1.stderr
        assert (project / "out/reports/place.expect.json").is_file()
        assert any(p.name.endswith(".kicad_pcb") for p in (project / "out/history/boards").iterdir())
        after_first_bytes = (project / "kicad/board.kicad_pcb").read_bytes()
        assert after_first_bytes != before_bytes

        snap_after = pcb.IDN.snapshot_text(after_first_bytes.decode("utf-8"))
        by_ref = {fp["reference"]: fp for fp in snap_after["footprints"].values()}
        assert by_ref["R1"]["at"] == [116.5, 107.5, 90] and by_ref["R1"]["layer"] == "F.Cu", by_ref["R1"]
        assert by_ref["C1"]["at"] == [126, 119, 180] and by_ref["C1"]["layer"] == "B.Cu", by_ref["C1"]

        # Second run with the same table changes zero bytes of the board and keeps place.expect.json intact.
        expect_before_p2 = (project / "out/reports/place.expect.json").read_bytes()
        p2 = run_pcb(project, "place", "--table", str(table))
        assert p2.returncode == 0, p2.stdout + p2.stderr
        assert (project / "kicad/board.kicad_pcb").read_bytes() == after_first_bytes
        assert (project / "out/reports/place.expect.json").read_bytes() == expect_before_p2

        # Geometry changes from place are refused by interface --apply; manual review with updated board hash passes.
        iface_apply = run_pcb(project, "interface", "--apply", "--expect", str(project / "out/reports/place.expect.json"))
        assert iface_apply.returncode == 1 and "interface.geometry_changed" in iface_apply.stderr, iface_apply.stderr
        change_interface(project, board_sha256=sha(project / "kicad/board.kicad_pcb"))
        rev_proc = record_review_cli(project, "/board_sha256")
        assert rev_proc.returncode == 0, rev_proc.stdout + rev_proc.stderr

        # DRC schematic parity stays clean (zero schematic_parity findings).
        run_pcb(project, "drc")
        drc_binding = json.loads((project / "out/reports/drc.binding.json").read_text())
        drc_raw = json.loads((project / drc_binding["raw_file"]).read_text())
        assert drc_raw.get("schematic_parity") == [], drc_raw.get("schematic_parity")

        # Repeated sheet instance: populate an empty board with two instances of channel.kicad_sch, then place both.
        rep_proj = fresh_project(root, name="repeated")
        shutil.rmtree(rep_proj / "simulations", ignore_errors=True)
        sys.path.insert(0, str(SKILL / "scripts"))
        import sexp
        import sym_flatten

        board_tree = sexp.parse((rep_proj / "kicad/board.kicad_pcb").read_text(encoding="utf-8"))
        empty_nodes = [board_tree[0]] + [
            n for n in board_tree[1:]
            if not (isinstance(n, list) and n and (str(n[0]) in ("footprint", "segment", "arc", "via", "zone")
                                                   or (str(n[0]) == "net" and len(n) >= 2 and str(n[1]) != "0")))
        ]
        (rep_proj / "kicad/board.kicad_pcb").write_text(sym_flatten.format_sexp(empty_nodes) + "\n", encoding="utf-8")
        tpl_sch = sexp.parse((TEMPLATE / "kicad/board.kicad_sch").read_text(encoding="utf-8"))
        r_sym = next(s for s in sexp.children(sexp.child(tpl_sch, "lib_symbols"), "symbol") if str(s[1]) == "Device:R")
        r_text = sym_flatten.format_sexp(r_sym, indent=2)
        root_uid = "c8208b3a-2e8e-5af9-989b-713a3ea6e6cb"
        s1_uid = "11000000-0000-4000-8000-000000000001"
        s2_uid = "11000000-0000-4000-8000-000000000002"
        (rep_proj / "kicad/channel.kicad_sch").write_text(f"""(kicad_sch
\t(version 20260306)
\t(generator "test")
\t(generator_version "1.0")
\t(uuid "22000000-0000-4000-8000-000000000001")
\t(paper "A4")
\t(lib_symbols
\t\t{r_text}
\t)
\t(symbol
\t\t(lib_id "Device:R")
\t\t(at 100 100 0)
\t\t(unit 1)
\t\t(exclude_from_sim no)
\t\t(in_bom yes)
\t\t(on_board yes)
\t\t(dnp no)
\t\t(uuid "33000000-0000-4000-8000-000000000001")
\t\t(property "Reference" "R?" (at 100 98 0) (effects (font (size 1.27 1.27))))
\t\t(property "Value" "4.7k" (at 100 102 0) (effects (font (size 1.27 1.27))))
\t\t(property "Footprint" "Resistor_SMD:R_0603_1608Metric" (at 100 100 0) (effects (font (size 1.27 1.27)) (hide yes)))
\t\t(property "Datasheet" "~" (at 100 100 0) (effects (font (size 1.27 1.27)) (hide yes)))
\t\t(pin "1" (uuid "33000000-0000-4000-8000-000000000011"))
\t\t(pin "2" (uuid "33000000-0000-4000-8000-000000000012"))
\t\t(instances
\t\t\t(project "board"
\t\t\t\t(path "/{root_uid}/{s1_uid}" (reference "R101") (unit 1))
\t\t\t\t(path "/{root_uid}/{s2_uid}" (reference "R201") (unit 1))
\t\t\t)
\t\t)
\t)
\t(embedded_fonts no)
)
""", encoding="utf-8")
        (rep_proj / "kicad/board.kicad_sch").write_text(f"""(kicad_sch
\t(version 20260306)
\t(generator "test")
\t(generator_version "1.0")
\t(uuid "{root_uid}")
\t(paper "A4")
\t(lib_symbols)
\t(sheet (at 100 40) (size 20 15) (uuid "{s1_uid}")
\t\t(property "Sheetname" "Ch1" (at 100 38 0) (effects (font (size 1.27 1.27))))
\t\t(property "Sheetfile" "channel.kicad_sch" (at 100 57 0) (effects (font (size 1.27 1.27))))
\t\t(instances (project "board" (path "/{root_uid}" (page "2"))))
\t)
\t(sheet (at 100 70) (size 20 15) (uuid "{s2_uid}")
\t\t(property "Sheetname" "Ch2" (at 100 68 0) (effects (font (size 1.27 1.27))))
\t\t(property "Sheetfile" "channel.kicad_sch" (at 100 87 0) (effects (font (size 1.27 1.27))))
\t\t(instances (project "board" (path "/{root_uid}" (page "3"))))
\t)
\t(sheet_instances (path "/" (page "1")))
\t(embedded_fonts no)
)
""", encoding="utf-8")
        (rep_proj / "expect").mkdir()
        (rep_proj / "expect/rep.json").write_text(json.dumps({"differences": [
            {"op": "added", "class": "footprint", "ident": "R101", "lib_id": "Resistor_SMD:R_0603_1608Metric",
             "value": "4.7k", "pad_nets": {"1": "unconnected-(R101-Pad1)", "2": "unconnected-(R101-Pad2)"}},
            {"op": "added", "class": "footprint", "ident": "R201", "lib_id": "Resistor_SMD:R_0603_1608Metric",
             "value": "4.7k", "pad_nets": {"1": "unconnected-(R201-Pad1)", "2": "unconnected-(R201-Pad2)"}},
        ]}), encoding="utf-8")
        u_proc = run_pcb(rep_proj, "update", "--adapter", "gui", "--expect", "expect/rep.json")
        assert u_proc.returncode == 0, u_proc.stdout + u_proc.stderr
        rep_tbl = root / "rep-place.yaml"
        rep_tbl.write_text(yaml.safe_dump([
            {"ref": "R101", "x": 110, "y": 110, "rotation": 90, "side": "top"},
            {"ref": "R201", "x": 125, "y": 110, "rotation": 270, "side": "bottom"},
        ]), encoding="utf-8")
        rp1 = run_pcb(rep_proj, "place", "--table", str(rep_tbl))
        assert rp1.returncode == 0, rp1.stdout + rp1.stderr
        rep_bytes = (rep_proj / "kicad/board.kicad_pcb").read_bytes()
        rp2 = run_pcb(rep_proj, "place", "--table", str(rep_tbl))
        assert rp2.returncode == 0 and (rep_proj / "kicad/board.kicad_pcb").read_bytes() == rep_bytes
        rep_snap = pcb.IDN.snapshot_text(rep_bytes.decode("utf-8"))
        rep_by_ref = {fp["reference"]: fp for fp in rep_snap["footprints"].values()}
        assert rep_by_ref["R101"]["path"] != rep_by_ref["R201"]["path"]
        assert rep_by_ref["R101"]["layer"] == "F.Cu" and rep_by_ref["R201"]["layer"] == "B.Cu"
        run_pcb(rep_proj, "drc")
        rep_drc_raw = json.loads((rep_proj / json.loads((rep_proj / "out/reports/drc.binding.json").read_text())["raw_file"]).read_text())
        assert rep_drc_raw.get("schematic_parity") == [], rep_drc_raw.get("schematic_parity")


def test_place_verify_board_refuses_mutations():
    """Whole-board verification rejects mutations to pad shape, layers, pad position, graphics and board setup."""
    pcb = load_pcb_module()
    base_text = (TEMPLATE / "kicad/board.kicad_pcb").read_text(encoding="utf-8")
    tree = pcb.sexp.parse(base_text)
    r1 = next(n for n in tree[1:] if isinstance(n, list) and n and str(n[0]) == "footprint"
              and str(pcb.prop(n, "Reference")) == "R1")
    at_node = pcb.sexp.child(r1, "at")
    rx, ry = float(at_node[1]), float(at_node[2])
    rang = float(at_node[3]) if len(at_node) > 3 else 0.0
    row = [{"ref": "R1", "x": rx, "y": ry, "rotation": rang, "side": "top"}]

    # Unchanged board passes.
    pcb.verify_place_board(base_text, base_text, row)

    def assert_refused(mutated_text: str, label: str):
        try:
            pcb.verify_place_board(base_text, mutated_text, row)
        except pcb.Refusal as err:
            assert err.code == "place.unexpected_change", f"{label}: {err.code}"
            return
        raise AssertionError(f"verify_place_board accepted mutation: {label}")

    sys.path.insert(0, str(SKILL / "scripts"))
    import sym_flatten

    def with_r1_mutation(fn):
        t = pcb.sexp.parse(base_text)
        fp = next(n for n in t[1:] if isinstance(n, list) and n and str(n[0]) == "footprint"
                  and str(pcb.prop(n, "Reference")) == "R1")
        fn(t, fp)
        return sym_flatten.format_sexp(t) + "\n"

    # 1. Pad shape changed on listed footprint.
    def mut_pad_shape(_t, fp):
        pad = pcb.sexp.child(fp, "pad")
        pad[3] = "circle"
    assert_refused(with_r1_mutation(mut_pad_shape), "pad shape")

    # 2. Pad copper layer changed on listed footprint.
    def mut_pad_layer(_t, fp):
        pad = pcb.sexp.child(fp, "pad")
        layers = pcb.sexp.child(pad, "layers")
        layers[1] = pcb.sexp.Quoted("B.Cu")
    assert_refused(with_r1_mutation(mut_pad_layer), "pad copper layer")

    # 3. Arbitrary pad offset on listed footprint.
    def mut_pad_at(_t, fp):
        pad = pcb.sexp.child(fp, "pad")
        pat = pcb.sexp.child(pad, "at")
        pat[1] = str(float(pat[1]) + 0.5)
    assert_refused(with_r1_mutation(mut_pad_at), "pad position")

    # 4. Footprint graphic layer changed on listed footprint.
    def mut_fp_gfx(_t, fp):
        gfx = next(c for c in fp[2:] if isinstance(c, list) and c and str(c[0]).startswith("fp_"))
        lay = pcb.sexp.child(gfx, "layer")
        lay[1] = pcb.sexp.Quoted("B.SilkS")
    assert_refused(with_r1_mutation(mut_fp_gfx), "footprint graphic layer")

    # 5. Footprint graphic endpoint coordinate shifted on listed footprint.
    def mut_fp_line_start(_t, fp):
        line = next(c for c in fp[2:] if isinstance(c, list) and c and str(c[0]) == "fp_line")
        start = pcb.sexp.child(line, "start")
        start[1] = str(float(start[1]) + 1.0)
    assert_refused(with_r1_mutation(mut_fp_line_start), "fp_line start coordinate")

    # 6. Footprint property text effects (font size) changed on listed footprint.
    def mut_prop_effects(_t, fp):
        ref_prop = next(c for c in fp[2:] if isinstance(c, list) and c and str(c[0]) == "property"
                        and str(c[1]) == "Reference")
        eff = pcb.sexp.child(ref_prop, "effects")
        font = pcb.sexp.child(eff, "font")
        sz = pcb.sexp.child(font, "size")
        sz[1] = "2"
    assert_refused(with_r1_mutation(mut_prop_effects), "property font size")

    # 7. Footprint property position shifted on listed footprint.
    def mut_prop_at(_t, fp):
        ref_prop = next(c for c in fp[2:] if isinstance(c, list) and c and str(c[0]) == "property"
                        and str(c[1]) == "Reference")
        pat = pcb.sexp.child(ref_prop, "at")
        pat[1] = str(float(pat[1]) + 1.0)
    assert_refused(with_r1_mutation(mut_prop_at), "property at position")

    # 8. Board setup changed.
    def mut_setup(t, _fp):
        setup = pcb.sexp.child(t, "setup")
        clr = pcb.sexp.child(setup, "pad_to_mask_clearance")
        clr[1] = "0.2"
    assert_refused(with_r1_mutation(mut_setup), "board setup")

    # 9. Permitted fp_arc flip exchanges start and end while reflecting Y; an unswapped or shifted arc is refused.
    def add_arc(t, fp, start_xy, mid_xy, end_xy, layer_name):
        fp.append([
            "fp_arc",
            ["start", str(start_xy[0]), str(start_xy[1])],
            ["mid", str(mid_xy[0]), str(mid_xy[1])],
            ["end", str(end_xy[0]), str(end_xy[1])],
            ["stroke", ["width", "0.12"], ["type", "solid"]],
            ["layer", pcb.sexp.Quoted(layer_name)],
            ["uuid", pcb.sexp.Quoted("12345678-1234-4123-8123-123456789abc")],
        ])

    def build_arc_board(side_bottom: bool, start_xy, mid_xy, end_xy):
        t = pcb.sexp.parse(base_text)
        fp = next(n for n in t[1:] if isinstance(n, list) and n and str(n[0]) == "footprint"
                  and str(pcb.prop(n, "Reference")) == "R1")
        if side_bottom:
            pcb.sexp.child(fp, "layer")[1] = pcb.sexp.Quoted("B.Cu")
            for c in fp[2:]:
                if not isinstance(c, list) or not c:
                    continue
                tag = str(c[0])
                if tag == "pad":
                    pat = pcb.sexp.child(c, "at")
                    pat[2] = str(-float(pat[2]))
                    lays = pcb.sexp.child(c, "layers")
                    for idx in range(1, len(lays)):
                        s = str(lays[idx])
                        if s.startswith("F."):
                            lays[idx] = pcb.sexp.Quoted("B." + s[2:])
                elif tag in ("property", "fp_text"):
                    pat = pcb.sexp.child(c, "at")
                    if pat is not None:
                        pat[2] = str(-float(pat[2]))
                    lay = pcb.sexp.child(c, "layer")
                    if lay and str(lay[1]).startswith("F."):
                        lay[1] = pcb.sexp.Quoted("B." + str(lay[1])[2:])
                    eff = pcb.sexp.child(c, "effects")
                    if eff is not None:
                        eff.append(["justify", "mirror"])
                elif tag.startswith("fp_"):
                    lay = pcb.sexp.child(c, "layer")
                    if lay and str(lay[1]).startswith("F."):
                        lay[1] = pcb.sexp.Quoted("B." + str(lay[1])[2:])
                    for sub in c[1:]:
                        if isinstance(sub, list) and sub and str(sub[0]) in ("start", "end", "mid", "center"):
                            sub[2] = str(-float(sub[2]))
        add_arc(t, fp, start_xy, mid_xy, end_xy, "B.SilkS" if side_bottom else "F.SilkS")
        return sym_flatten.format_sexp(t) + "\n"

    arc_before = build_arc_board(False, (4.81, -1.33), (3.81, -0.33), (2.81, -1.33))
    arc_flipped_ok = build_arc_board(True, (2.81, 1.33), (3.81, 0.33), (4.81, 1.33))
    arc_flipped_bad_end = build_arc_board(True, (2.81, 1.33), (3.81, 0.33), (5.81, 1.33))
    arc_flipped_bad_mid = build_arc_board(True, (2.81, 1.33), (3.81, 2.33), (4.81, 1.33))
    arc_flipped_near_end_mid = build_arc_board(True, (2.81, 1.33), (4.8099, 1.3299), (4.81, 1.33))
    flip_row = [{"ref": "R1", "x": rx, "y": ry, "rotation": rang, "side": "bottom"}]
    pcb.verify_place_board(arc_before, arc_flipped_ok, flip_row)
    for label, bad_board in (
        ("shifted arc endpoint", arc_flipped_bad_end),
        ("complementary arc mid", arc_flipped_bad_mid),
        ("near-endpoint shifted mid", arc_flipped_near_end_mid),
    ):
        try:
            pcb.verify_place_board(arc_before, bad_board, flip_row)
            raise AssertionError(f"verify_place_board accepted {label}")
        except pcb.Refusal as err:
            assert err.code == "place.unexpected_change", (label, err.code)

    # 10. Shallow arc whose flipped midpoint stays on the unreflected side of the chord is refused.
    flat_before = build_arc_board(False, (-1.0, 0.0), (0.0, 0.0004), (1.0, 0.0))
    flat_bad = build_arc_board(True, (1.0, 0.0), (0.0, 0.0004), (-1.0, 0.0))
    try:
        pcb.verify_place_board(flat_before, flat_bad, flip_row)
        raise AssertionError("verify_place_board accepted unreflected shallow fp_arc midpoint")
    except pcb.Refusal as err:
        assert err.code == "place.unexpected_change", err.code

    # 11. Permitted fp_arc midpoint normalization, reordered UUIDs, and reordered property without uuid.
    asym_before_tree = pcb.sexp.parse(build_arc_board(False, (-1.0, 0.5), (0.0, 1.0), (1.0, 0.25)))
    asym_after_tree = pcb.sexp.parse(build_arc_board(True, (-1.0, -0.5), (0.077254, -0.993034), (1.0, -0.25)))
    for tree_obj in (asym_before_tree, asym_after_tree):
        fp_obj = next(n for n in tree_obj[1:] if isinstance(n, list) and n and str(n[0]) == "footprint"
                      and str(pcb.prop(n, "Reference")) == "R1")
        for c in fp_obj[2:]:
            if isinstance(c, list) and c and str(c[0]) == "property" and str(c[1]) == "Datasheet":
                c[:] = [sub for sub in c if not (isinstance(sub, list) and sub and str(sub[0]) == "uuid")]
    asym_fp = next(n for n in asym_after_tree[1:] if isinstance(n, list) and n and str(n[0]) == "footprint"
                   and str(pcb.prop(n, "Reference")) == "R1")
    prop_idxs = [i for i, c in enumerate(asym_fp) if isinstance(c, list) and c and str(c[0]) == "property"]
    ds_idx = next(i for i in prop_idxs if str(asym_fp[i][1]) == "Datasheet")
    asym_fp[prop_idxs[0]], asym_fp[ds_idx] = asym_fp[ds_idx], asym_fp[prop_idxs[0]]
    gfx_idxs = [i for i, c in enumerate(asym_fp) if isinstance(c, list) and c and str(c[0]).startswith("fp_")]
    assert len(prop_idxs) >= 2 and len(gfx_idxs) >= 2
    asym_fp[gfx_idxs[0]], asym_fp[gfx_idxs[-1]] = asym_fp[gfx_idxs[-1]], asym_fp[gfx_idxs[0]]
    pcb.verify_place_board(
        sym_flatten.format_sexp(asym_before_tree) + "\n",
        sym_flatten.format_sexp(asym_after_tree) + "\n",
        flip_row,
    )


def test_model_closure_includes_kiprjmod_and_refuses_escape() -> None:
    """closure_paths() includes existing ${KIPRJMOD} 3D models from board and local footprints and refuses escapes."""
    pcb = load_pcb_module()
    with tempfile.TemporaryDirectory(prefix="pcb-models-") as tmp:
        project = fresh_project(Path(tmp))
        models_dir = project / "kicad/models"
        models_dir.mkdir()
        (models_dir / "part.step").write_text("ISO-10303-21;\nEND-ISO-10303-21;\n", encoding="utf-8")
        (models_dir / "local.wrl").write_text("#VRML V2.0 utf8\n", encoding="utf-8")
        local_pretty = project / "kicad/Local.pretty"
        local_pretty.mkdir()
        (local_pretty / "P1.kicad_mod").write_text(
            '(footprint "P1"\n\t(model "${KIPRJMOD}/models/local.wrl" (offset (xyz 0 0 0)))\n'
            '\t(model "${KIPRJMOD}/models/missing.stp" (offset (xyz 0 0 0)))\n)\n',
            encoding="utf-8",
        )
        board_p = project / "kicad/board.kicad_pcb"
        board_txt = board_p.read_text(encoding="utf-8")
        board_p.write_text(
            board_txt.replace(
                '${KICAD10_3DMODEL_DIR}/Resistor_SMD.3dshapes/R_0603_1608Metric.step',
                '${KIPRJMOD}/models/part.step',
                1,
            ),
            encoding="utf-8",
        )
        closure = pcb.closure_paths(project, "drc")
        assert "kicad/models/part.step" in closure, closure
        assert "kicad/models/local.wrl" in closure, closure
        assert "kicad/models/missing.stp" not in closure, closure

        # Directory symbolic link followed by .. is refused rather than collapsed onto a different file.
        nested_dir = models_dir / "a" / "nested"
        nested_dir.mkdir(parents=True)
        (models_dir / "a" / "part.step").write_text("ISO-10303-21;\n/* nested */\nEND-ISO-10303-21;\n", encoding="utf-8")
        (models_dir / "link").symlink_to("a/nested", target_is_directory=True)
        board_p.write_text(
            board_txt.replace(
                '${KICAD10_3DMODEL_DIR}/Resistor_SMD.3dshapes/R_0603_1608Metric.step',
                '${KIPRJMOD}/models/link/../part.step',
                1,
            ),
            encoding="utf-8",
        )
        try:
            pcb.closure_paths(project, "drc")
            raise AssertionError("directory symlink with .. must be refused")
        except pcb.Refusal as err:
            assert err.code == "pcb.external_model" and err.status == 2, (err.code, err.status)

        # Escaping path outside the project is refused.
        board_p.write_text(
            board_txt.replace(
                '${KICAD10_3DMODEL_DIR}/Resistor_SMD.3dshapes/R_0603_1608Metric.step',
                '${KIPRJMOD}/../../escape.step',
                1,
            ),
            encoding="utf-8",
        )
        try:
            pcb.closure_paths(project, "drc")
            raise AssertionError("escaping 3D model path must be refused")
        except pcb.Refusal as err:
            assert err.code == "pcb.external_model" and err.status == 2, (err.code, err.status)


def test_route_freerouting_locked_traces_and_failures() -> None:
    """pcb.py route checks whole-board invariants, preserves locked traces, and refuses incomplete routes."""
    pcb = load_pcb_module()
    sys.path.insert(0, str(SKILL / "scripts"))
    import sym_flatten

    base_text = (TEMPLATE / "kicad/board.kicad_pcb").read_text(encoding="utf-8")
    tree = pcb.sexp.parse(base_text)
    locked_tree = [tree[0]]
    unlocked_removed = []
    locked_added = False
    for node in tree[1:]:
        if isinstance(node, list) and node and str(node[0]) in ("segment", "arc", "via"):
            if str(node[0]) == "segment" and not locked_added:
                seg = json.loads(json.dumps(node))
                seg.append(["locked", "yes"])
                locked_tree.append(seg)
                locked_added = True
            else:
                unlocked_removed.append(node)
            continue
        locked_tree.append(node)
    assert locked_added and unlocked_removed
    prior_text = sym_flatten.format_sexp(locked_tree) + "\n"

    # Adding unlocked tracks and reordering (locked yes) inside the locked segment passes verify_route_board.
    after_tree = pcb.sexp.parse(prior_text)
    for node in after_tree[1:]:
        if isinstance(node, list) and node and str(node[0]) == "segment":
            lk = pcb.sexp.child(node, "locked")
            if lk is not None:
                node.remove(lk)
                node.insert(4, lk)
    after_tree.extend(unlocked_removed)
    pcb.verify_route_board(prior_text, sym_flatten.format_sexp(after_tree) + "\n")

    # Mutating a footprint, zone or net is refused with route.unexpected_change.
    for label, mutated in (
        ("footprint", prior_text.replace('(property "Value" "10k"', '(property "Value" "20k"', 1)),
        ("zone", prior_text.replace("(xy 101 101)", "(xy 102 101)", 1)),
        ("net", prior_text.replace('(net "/N_RC")', '(net "/N_CHANGED")', 1)),
    ):
        assert mutated != prior_text, f"{label} replacement was a no-op"
        try:
            pcb.verify_route_board(prior_text, mutated)
            raise AssertionError(f"verify_route_board accepted {label} mutation")
        except pcb.Refusal as err:
            assert err.code == "route.unexpected_change" and err.status == 1, (label, err.code, err.status)

    # Unlocking or deleting a locked segment is refused with route.locked_changed.
    for label, mutated in (
        ("unlocked_seg", prior_text.replace("(locked yes)", "(locked no)", 1)),
        ("deleted_locked_seg", base_text.replace("(locked yes)", "")),
    ):
        try:
            pcb.verify_route_board(prior_text, mutated)
            raise AssertionError(f"verify_route_board accepted {label}")
        except pcb.Refusal as err:
            assert err.code == "route.locked_changed" and err.status == 1, (label, err.code, err.status)

    # CLI validation rejects non-positive --max-passes / --timeout and native execution before container launch.
    with tempfile.TemporaryDirectory(prefix="pcb-route-") as tmp:
        project = fresh_project(Path(tmp))
        bad_mp = run_pcb(project, "route", "--max-passes", "0")
        assert bad_mp.returncode == 2 and "route.args_invalid" in bad_mp.stderr, bad_mp.stderr
        bad_to = run_pcb(project, "route", "--timeout", "0")
        assert bad_to.returncode == 2 and "route.args_invalid" in bad_to.stderr, bad_to.stderr

        native_proj = fresh_project(Path(tmp), name="native-route")
        lock_p = native_proj / "toolchain.lock.json"
        lock_doc = json.loads(lock_p.read_text(encoding="utf-8"))
        lock_doc["execution"] = "native"
        lock_doc.pop("container", None)
        lock_p.write_text(json.dumps(lock_doc, indent=2) + "\n", encoding="utf-8")
        nat_proc = run_pcb(native_proj, "route")
        assert nat_proc.returncode == 2 and "route.container_only" in nat_proc.stderr, nat_proc.stderr

        if pcb.image_id(pcb.DEFAULT_IMAGE) is None:
            print("  skip image portion of test_route_freerouting_locked_traces_and_failures (image absent)")
            return

        # Live container route on board with 1 locked trace and remaining tracks stripped.
        pcb_path = project / "kicad/board.kicad_pcb"
        pcb_path.write_text(prior_text, encoding="utf-8")
        proc = run_pcb(project, "route", "--max-passes", "20", "--timeout", "120")
        assert proc.returncode == 0, proc.stdout + proc.stderr
        assert "drc --refill-zones" in proc.stdout
        assert (project / "out/reports/route.result.json").is_file()
        assert (project / "out/reports/route.expect.json").is_file()
        assert any(p.name.endswith(".kicad_pcb") for p in (project / "out/history/boards").iterdir())
        # Post-route DRC with zone refill passes with zero violations, zero unconnected items and clean parity.
        drc = run_pcb(project, "drc", "--refill-zones")
        assert drc.returncode == 0, drc.stdout + drc.stderr
        drc_raw = json.loads((project / json.loads((project / "out/reports/drc.binding.json").read_text())["raw_file"]).read_text())
        assert drc_raw.get("violations") == [], drc_raw.get("violations")
        assert drc_raw.get("unconnected_items") == [], drc_raw.get("unconnected_items")
        assert drc_raw.get("schematic_parity") == [], drc_raw.get("schematic_parity")

        # Incomplete route refusal keeps the live input board unchanged even when project sets unconnected_items=ignore.
        inc_proj = fresh_project(Path(tmp), name="incomplete")
        inc_pcb = inc_proj / "kicad/board.kicad_pcb"
        inc_pro = inc_proj / "kicad/board.kicad_pro"
        pro_doc = json.loads(inc_pro.read_text(encoding="utf-8"))
        pro_doc.setdefault("board", {}).setdefault("design_settings", {}).setdefault("rule_severities", {})["unconnected_items"] = "ignore"
        inc_pro.write_text(json.dumps(pro_doc, indent=2) + "\n", encoding="utf-8")
        inc_pro_before = inc_pro.read_bytes()
        # Move R1 outside the board outline so Freerouting cannot connect its pads.
        inc_text = prior_text.replace("(at 115 106)", "(at 200 200)", 1)
        inc_pcb.write_text(inc_text, encoding="utf-8")
        inc_before = inc_pcb.read_bytes()
        inc_proc = run_pcb(inc_proj, "route", "--max-passes", "5", "--timeout", "60")
        assert inc_proc.returncode == 1 and "route.incomplete" in inc_proc.stderr, inc_proc.stderr
        assert inc_pcb.read_bytes() == inc_before
        assert inc_pro.read_bytes() == inc_pro_before


TESTS = [value for name, value in sorted(globals().items()) if name.startswith("test_") and callable(value)]


def main(argv: list[str]) -> int:
    pattern = argv[0] if argv else ""
    failed = 0
    for fn in TESTS:
        if pattern and pattern not in fn.__name__:
            continue
        try:
            fn()
            print(f"pass {fn.__name__}")
        except AssertionError as err:
            failed += 1
            print(f"FAIL {fn.__name__}: {err}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
