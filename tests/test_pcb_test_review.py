# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Tests for skills/pcb-test-review/scripts/pcb_review.py.

Run with:
  uv run tests/test_pcb_test_review.py
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/pcb-test-review/scripts/pcb_review.py"


def run_cli(*args: str, cwd: Path | None = None) -> tuple[int, str, str]:
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=cwd or ROOT,
        capture_output=True,
        text=True,
        timeout=30,
    )
    return proc.returncode, proc.stdout, proc.stderr


def test_erc_summary(tmp: Path) -> None:
    clean = tmp / "erc-clean.json"
    clean.write_text(json.dumps({
        "source": "board.kicad_sch",
        "kicad_version": "10.0.5",
        "sheets": [{"path": "/", "violations": []}],
    }))
    rc, out, _ = run_cli("erc-summary", "--report", str(clean), "--json")
    assert rc == 0, out
    data = json.loads(out)
    assert data["status"] == "pass" and data["counts"]["errors"] == 0

    warn = tmp / "erc-warn.json"
    warn.write_text(json.dumps({
        "source": "board.kicad_sch",
        "kicad_version": "10.0.5",
        "sheets": [{
            "path": "/power/",
            "violations": [
                {"type": "pin_not_connected", "severity": "warning", "description": "Unconnected pin", "excluded": False},
                {"type": "power_pin_not_driven", "severity": "error", "description": "Waived", "excluded": True},
            ],
        }],
    }))
    rc, out, _ = run_cli("erc-summary", "--report", str(warn), "--json")
    assert rc == 1, out
    data = json.loads(out)
    assert data["counts"]["warnings"] == 1 and data["counts"]["exclusions"] == 1

    rc, out, _ = run_cli("erc-summary", "--report", str(warn), "--allow-warnings", "--json")
    assert rc == 0, out

    bad = tmp / "erc-bad.json"
    bad.write_text("{}")
    rc, _, err = run_cli("erc-summary", "--report", str(bad))
    assert rc == 2 and "sheets" in err


def test_drc_summary(tmp: Path) -> None:
    clean = tmp / "drc-clean.json"
    clean.write_text(json.dumps({
        "source": "board.kicad_pcb",
        "kicad_version": "10.0.5",
        "violations": [],
        "unconnected_items": [],
        "schematic_parity": [],
    }))
    rc, out, _ = run_cli("drc-summary", "--report", str(clean), "--json")
    assert rc == 0, out

    parity_fail = tmp / "drc-parity.json"
    parity_fail.write_text(json.dumps({
        "source": "board.kicad_pcb",
        "kicad_version": "10.0.5",
        "violations": [],
        "unconnected_items": [],
        "schematic_parity": [
            {"type": "missing_footprint", "severity": "error", "description": "Missing R9"},
        ],
    }))
    rc, out, _ = run_cli("drc-summary", "--report", str(parity_fail), "--json")
    assert rc == 1, out
    data = json.loads(out)
    assert data["counts"]["schematic_parity"] == 1

    unconn_fail = tmp / "drc-unconn.json"
    unconn_fail.write_text(json.dumps({
        "source": "board.kicad_pcb",
        "kicad_version": "10.0.5",
        "violations": [],
        "unconnected_items": [
            {"type": "unconnected_items", "severity": "error", "description": "Unconnected pad"},
        ],
        "schematic_parity": [],
    }))
    rc, out, _ = run_cli("drc-summary", "--report", str(unconn_fail), "--allow-warnings", "--json")
    assert rc == 1, out


def test_netlist_check(tmp: Path) -> None:
    xml_path = tmp / "design.xml"
    xml_path.write_text(
        """<?xml version="1.0" encoding="UTF-8"?>
<export version="E">
  <components>
    <comp ref="J1"><value>Conn_01x02</value></comp>
    <comp ref="R1"><value>10k</value></comp>
    <comp ref="C1"><value>100nF</value></comp>
  </components>
  <nets>
    <net code="1" name="/VIN">
      <node ref="J1" pin="1"/>
      <node ref="R1" pin="1"/>
    </net>
    <net code="2" name="/GND">
      <node ref="J1" pin="2"/>
      <node ref="C1" pin="2"/>
    </net>
    <net code="3" name="/DANGLING">
      <node ref="R1" pin="2"/>
    </net>
  </nets>
</export>
""",
        encoding="utf-8",
    )

    expect_ok = tmp / "expect-ok.json"
    expect_ok.write_text(json.dumps({
        "pin_nets": [
            {"ref": "J1", "pin": "1", "net": "/VIN"},
            {"ref": "J1", "pin": "2", "net": "/GND"},
        ],
        "required_nets": ["/VIN", "/GND"],
        "component_values": [{"ref": "R1", "value": "10k"}],
    }))
    rc, out, _ = run_cli("netlist-check", "--netlist", str(xml_path), "--expect", str(expect_ok), "--json")
    assert rc == 0, out

    expect_fail = tmp / "expect-fail.json"
    expect_fail.write_text(json.dumps({
        "pin_nets": [{"ref": "J1", "pin": "1", "net": "/3V3"}],
        "required_nets": ["/MISSING"],
        "component_values": [{"ref": "R1", "value": "22k"}],
        "forbidden_single_pin_nets": True,
    }))
    rc, out, _ = run_cli("netlist-check", "--netlist", str(xml_path), "--expect", str(expect_fail), "--json")
    assert rc == 1, out
    kinds = sorted(f["kind"] for f in json.loads(out)["findings"])
    assert kinds == [
        "component_value_mismatch",
        "pin_net_mismatch",
        "required_net_missing",
        "single_pin_net",
    ], kinds


def test_dft_check(tmp: Path) -> None:
    board = tmp / "board.kicad_pcb"
    board.write_text(
        """(kicad_pcb (version 20240108)
  (net 0 "")
  (net 1 "/VIN")
  (net 2 "/GND")
  (net 3 "/SIG")
  (footprint "TestPoint:TestPoint_Pad_D1.0mm"
    (property "Reference" "TP1")
    (pad "1" smd circle (at 0 0) (size 1.0 1.0) (layers "F.Cu" "F.Mask") (net 1 "/VIN"))
  )
  (footprint "TestPoint:TestPoint_Pad_D0.5mm"
    (property "Reference" "TP2")
    (pad "1" smd circle (at 5 0) (size 0.5 0.5) (layers "F.Cu" "F.Mask") (net 2 "/GND"))
  )
)
""",
        encoding="utf-8",
    )

    # Checking /VIN only with 0.8 mm minimum fails because TP2 is undersized on the board.
    rc, out, _ = run_cli("dft-check", "--board", str(board), "--min-pad-mm", "0.8", "--nets", "/VIN", "--json")
    assert rc == 1, out
    data = json.loads(out)
    assert data["summary"]["undersized_pads"] == 1
    assert data["missing_nets"] == []

    # Checking /VIN and /GND with 0.5 mm minimum passes.
    rc, out, _ = run_cli("dft-check", "--board", str(board), "--min-pad-mm", "0.5", "--nets", "/VIN", "/GND", "--json")
    assert rc == 0, out

    # Checking all nets finds /SIG missing.
    rc, out, _ = run_cli("dft-check", "--board", str(board), "--min-pad-mm", "0.5", "--json")
    assert rc == 1, out
    data = json.loads(out)
    assert data["missing_nets"] == ["/SIG"]


def test_trace_current(tmp: Path) -> None:
    rc, out, _ = run_cli(
        "trace-current", "--current-a", "2.0", "--copper-oz", "1.0", "--temp-rise-c", "10", "--width-mm", "1.0", "--json"
    )
    assert rc == 0, out
    data = json.loads(out)
    assert data["status"] == "pass" and data["results"]["min_width_mm"] < 1.0

    rc, out, _ = run_cli(
        "trace-current", "--current-a", "2.0", "--copper-oz", "1.0", "--temp-rise-c", "10", "--width-mm", "0.2", "--json"
    )
    assert rc == 1, out

    rc, out_ext, _ = run_cli("trace-current", "--current-a", "1.0", "--copper-oz", "1.0", "--temp-rise-c", "10", "--json")
    rc2, out_int, _ = run_cli(
        "trace-current", "--current-a", "1.0", "--copper-oz", "1.0", "--temp-rise-c", "10", "--internal", "--json"
    )
    assert rc == 0 and rc2 == 0
    assert json.loads(out_int)["results"]["min_width_mm"] > json.loads(out_ext)["results"]["min_width_mm"]

    rc, _, err = run_cli("trace-current", "--current-a", "-1.0")
    assert rc == 2 and "greater than zero" in err


def main() -> int:
    tests = [
        ("test_erc_summary", test_erc_summary),
        ("test_drc_summary", test_drc_summary),
        ("test_netlist_check", test_netlist_check),
        ("test_dft_check", test_dft_check),
        ("test_trace_current", test_trace_current),
    ]
    failed = 0
    with tempfile.TemporaryDirectory() as td:
        for name, fn in tests:
            sub = Path(td) / name
            sub.mkdir()
            try:
                fn(sub)
                print(f"ok   {name}")
            except Exception as err:  # noqa: BLE001
                failed += 1
                print(f"FAIL {name}: {type(err).__name__}: {err}")
    print(f"\n{len(tests) - failed}/{len(tests)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
