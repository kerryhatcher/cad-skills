#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Offline acceptance tests for skills/pcb-design/scripts/sym_flatten.py.

Runs in CI with no container image. Compares flattened output against the KiCad 10.0.5
74xx:74HC165 reference schematic fixture and tests multi-unit chains, property overrides,
missing parents and extends cycles.
"""

from __future__ import annotations

import copy
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/pcb-design"
FIXTURE = ROOT / "tests/fixtures/sym-flatten/74hc165-reference.kicad_sch"

sys.path.insert(0, str(SKILL / "scripts"))
import sexp  # noqa: E402
import sym_flatten  # noqa: E402


def _build_derived_74hc165_lib(ref_sym: list) -> str:
    """Build a synthetic 74LS165 -> 74HC165 library from the KiCad 10.0.5 reference symbol."""
    parent_items: list = ["symbol", sexp.Quoted("74LS165")]
    child_items: list = ["symbol", sexp.Quoted("74HC165"), ["extends", sexp.Quoted("74LS165")]]
    for item in ref_sym[2:]:
        if not isinstance(item, list) or not item:
            continue
        tag = str(item[0])
        if tag == "property":
            pname = str(item[1])
            p_copy = copy.deepcopy(item)
            if pname == "Value":
                p_copy[2] = sexp.Quoted("74LS165")
            elif pname == "Datasheet":
                p_copy[2] = sexp.Quoted("https://example.invalid/74ls165.pdf")
            elif pname == "Description":
                p_copy[2] = sexp.Quoted("Parent description")
            elif pname == "ki_keywords":
                p_copy[2] = sexp.Quoted("parent keywords")
            parent_items.append(p_copy)
            # Child overrides every property except Reference (which stays parent-only to test inheritance)
            if pname != "Reference":
                child_items.append(copy.deepcopy(item))
        elif tag == "symbol":
            u_copy = copy.deepcopy(item)
            u_copy[1] = sexp.Quoted(str(u_copy[1]).replace("74HC165_", "74LS165_", 1))
            parent_items.append(u_copy)
        elif tag == "embedded_fonts":
            parent_items.append(copy.deepcopy(item))
            child_items.append(copy.deepcopy(item))
        else:
            parent_items.append(copy.deepcopy(item))
    lib_tree = ["kicad_symbol_lib", ["version", "20241209"], ["generator", sexp.Quoted("test")], parent_items, child_items]
    return sym_flatten.format_sexp(lib_tree) + "\n"


def test_74hc165_matches_kicad_reference_without_image() -> None:
    """Flattening a derived 74HC165 equals the KiCad 10.0.5 embedded reference after sexp normalization."""
    ref_tree = sexp.parse(FIXTURE.read_text(encoding="utf-8"))
    ref_sym = sexp.child(sexp.child(ref_tree, "lib_symbols"), "symbol")
    assert ref_sym is not None and str(ref_sym[1]) == "74xx:74HC165"

    derived_lib = _build_derived_74hc165_lib(ref_sym)
    with tempfile.TemporaryDirectory(prefix="sym-flat-ci-") as tmp:
        lib_file = Path(tmp) / "74xx.kicad_sym"
        lib_file.write_text(derived_lib, encoding="utf-8")
        proc = subprocess.run(
            ["uv", "run", "--no-project", "--no-config", str(SKILL / "scripts/sym_flatten.py"),
             "--lib", str(lib_file), "--symbol", "74HC165", "--nickname", "74xx"],
            capture_output=True, text=True,
        )
        assert proc.returncode == 0, proc.stderr
        assert sexp.parse(proc.stdout) == ref_sym, "flattened 74HC165 differs from KiCad 10.0.5 reference"


def test_multi_unit_chain_override_missing_parent_and_cycle() -> None:
    """Multi-unit inheritance chains, property overrides, missing parents and cycles behave as specified."""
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

    with tempfile.TemporaryDirectory(prefix="sym-flat-edge-") as tmp:
        lib_file = Path(tmp) / "test.kicad_sym"
        lib_file.write_text(synthetic_lib, encoding="utf-8")
        cli = ["uv", "run", "--no-project", "--no-config", str(SKILL / "scripts/sym_flatten.py")]
        for sym_name, want_code in (("Orphan", "sym.parent_missing"), ("LoopA", "sym.extends_cycle"),
                                    ("NoSuch", "sym.not_found")):
            proc = subprocess.run(cli + ["--lib", str(lib_file), "--symbol", sym_name],
                                  capture_output=True, text=True)
            assert proc.returncode == 1 and want_code in proc.stderr, (sym_name, proc.returncode, proc.stderr)
        miss_file = subprocess.run(cli + ["--lib", str(Path(tmp) / "absent.kicad_sym"), "--symbol", "DualChild"],
                                   capture_output=True, text=True)
        assert miss_file.returncode == 2 and "cli.input_missing" in miss_file.stderr, miss_file.stderr


def main() -> int:
    tests = [value for name, value in sorted(globals().items()) if name.startswith("test_") and callable(value)]
    failed = 0
    for fn in tests:
        try:
            fn()
            print(f"ok   {fn.__name__}")
        except AssertionError as err:
            failed += 1
            print(f"FAIL {fn.__name__}: {err}")
    print(f"\n{len(tests) - failed}/{len(tests)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
