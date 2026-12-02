#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Automated PCB test and review helper CLI.

This script parses KiCad ERC and DRC JSON reports, examines KiCad XML
netlists against expectations, inspects KiCad PCB files for DFT test
points, and calculates trace current limits.

Exit codes:
  0  All examined checks passed.
  1  One or more design, rule, or test findings occurred.
  2  Invalid arguments, missing file, or unsupported input format.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any


# ---------------------------------------------------------------------------
# Minimal S-expression parser for .kicad_pcb files
# ---------------------------------------------------------------------------


def parse_sexp(text: str) -> list[Any]:
    """Parse a KiCad S-expression string into nested Python lists and strings."""
    tokens: list[str] = []
    i = 0
    length = len(text)
    while i < length:
        ch = text[i]
        if ch.isspace():
            i += 1
        elif ch in "()":
            tokens.append(ch)
            i += 1
        elif ch == '"':
            buf = ['"']
            i += 1
            while i < length:
                c = text[i]
                buf.append(c)
                if c == "\\" and i + 1 < length:
                    i += 1
                    buf.append(text[i])
                elif c == '"':
                    i += 1
                    break
                i += 1
            tokens.append("".join(buf))
        else:
            start = i
            while i < length and not text[i].isspace() and text[i] not in "()":
                i += 1
            tokens.append(text[start:i])

    stack: list[list[Any]] = [[]]
    for tok in tokens:
        if tok == "(":
            node: list[Any] = []
            stack[-1].append(node)
            stack.append(node)
        elif tok == ")":
            if len(stack) == 1:
                raise ValueError("Unexpected closing parenthesis in S-expression.")
            stack.pop()
        elif tok.startswith('"') and tok.endswith('"') and len(tok) >= 2:
            inner = tok[1:-1].replace('\\"', '"').replace("\\\\", "\\")
            stack[-1].append(inner)
        else:
            stack[-1].append(tok)

    if len(stack) != 1:
        raise ValueError("Unclosed parenthesis in S-expression.")
    return stack[0]


def child_lists(node: list[Any], tag: str) -> list[list[Any]]:
    """Return all direct child lists that start with the given tag."""
    return [item for item in node[1:] if isinstance(item, list) and item and item[0] == tag]


def first_child(node: list[Any], tag: str) -> list[Any] | None:
    """Return the first direct child list with the given tag, or None."""
    for item in node[1:]:
        if isinstance(item, list) and item and item[0] == tag:
            return item
    return None


# ---------------------------------------------------------------------------
# Output helpers
# ---------------------------------------------------------------------------


def emit(payload: dict[str, Any], as_json: bool, lines: list[str]) -> None:
    """Print structured JSON or short plain-text summary lines."""
    if as_json:
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        for line in lines:
            print(line)


def load_json_file(path: Path) -> dict[str, Any]:
    """Read a JSON object from disk, or raise ValueError with a clear message."""
    if not path.is_file():
        raise ValueError(f"File not found: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as err:
        raise ValueError(f"Cannot read JSON from {path}: {err}") from err
    if not isinstance(data, dict):
        raise ValueError(f"Expected a JSON object in {path}.")
    return data


# ---------------------------------------------------------------------------
# Subcommand: erc-summary
# ---------------------------------------------------------------------------


def cmd_erc_summary(args: argparse.Namespace) -> int:
    """Summarize a KiCad JSON ERC report."""
    report_path = Path(args.report)
    data = load_json_file(report_path)

    sheets = data.get("sheets")
    if not isinstance(sheets, list):
        raise ValueError("ERC report has no 'sheets' list. Export with kicad-cli sch erc --format json.")

    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    exclusions: list[dict[str, Any]] = []
    other: list[dict[str, Any]] = []

    for sheet in sheets:
        if not isinstance(sheet, dict):
            continue
        sheet_path = sheet.get("path", "/")
        for v in sheet.get("violations", []) or []:
            if not isinstance(v, dict):
                continue
            entry = {
                "sheet": sheet_path,
                "type": v.get("type", "unknown"),
                "severity": v.get("severity", "error"),
                "description": v.get("description", ""),
                "excluded": bool(v.get("excluded", False)),
            }
            if entry["excluded"]:
                exclusions.append(entry)
            elif entry["severity"] == "error":
                errors.append(entry)
            elif entry["severity"] == "warning":
                warnings.append(entry)
            else:
                other.append(entry)

    failed = bool(errors) or (bool(warnings) and not args.allow_warnings) or bool(other)
    status = "fail" if failed else "pass"

    payload = {
        "command": "erc-summary",
        "status": status,
        "report": str(report_path),
        "kicad_version": data.get("kicad_version", "unknown"),
        "source": data.get("source", "unknown"),
        "counts": {
            "sheets": len(sheets),
            "errors": len(errors),
            "warnings": len(warnings),
            "other": len(other),
            "exclusions": len(exclusions),
        },
        "errors": errors,
        "warnings": warnings,
        "other": other,
        "exclusions": exclusions,
    }

    lines = [
        f"ERC status: {status}",
        f"Source: {payload['source']} (KiCad {payload['kicad_version']})",
        f"Errors: {len(errors)}, Warnings: {len(warnings)}, Exclusions: {len(exclusions)}",
    ]
    for item in errors + ([] if args.allow_warnings else warnings) + other:
        lines.append(f"  [{item['severity']}] {item['sheet']} {item['type']}: {item['description']}")

    emit(payload, args.json, lines)
    return 1 if failed else 0


# ---------------------------------------------------------------------------
# Subcommand: drc-summary
# ---------------------------------------------------------------------------


def cmd_drc_summary(args: argparse.Namespace) -> int:
    """Summarize a KiCad JSON DRC report, including unconnected and parity items."""
    report_path = Path(args.report)
    data = load_json_file(report_path)

    if "violations" not in data and "unconnected_items" not in data:
        raise ValueError("DRC report has no 'violations' key. Export with kicad-cli pcb drc --format json.")

    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    exclusions: list[dict[str, Any]] = []
    unconnected: list[dict[str, Any]] = []
    parity: list[dict[str, Any]] = []

    for v in data.get("violations", []) or []:
        if not isinstance(v, dict):
            continue
        entry = {
            "type": v.get("type", "unknown"),
            "severity": v.get("severity", "error"),
            "description": v.get("description", ""),
            "excluded": bool(v.get("excluded", False)),
        }
        if entry["excluded"]:
            exclusions.append(entry)
        elif entry["severity"] == "warning":
            warnings.append(entry)
        else:
            errors.append(entry)

    for item in data.get("unconnected_items", []) or []:
        if isinstance(item, dict):
            unconnected.append({
                "type": item.get("type", "unconnected_items"),
                "severity": item.get("severity", "error"),
                "description": item.get("description", ""),
            })

    for item in data.get("schematic_parity", []) or []:
        if isinstance(item, dict):
            parity.append({
                "type": item.get("type", "schematic_parity"),
                "severity": item.get("severity", "error"),
                "description": item.get("description", ""),
            })

    failed = (
        bool(errors)
        or bool(unconnected)
        or bool(parity)
        or (bool(warnings) and not args.allow_warnings)
    )
    status = "fail" if failed else "pass"

    payload = {
        "command": "drc-summary",
        "status": status,
        "report": str(report_path),
        "kicad_version": data.get("kicad_version", "unknown"),
        "source": data.get("source", "unknown"),
        "counts": {
            "errors": len(errors),
            "warnings": len(warnings),
            "exclusions": len(exclusions),
            "unconnected": len(unconnected),
            "schematic_parity": len(parity),
        },
        "errors": errors,
        "warnings": warnings,
        "exclusions": exclusions,
        "unconnected": unconnected,
        "schematic_parity": parity,
    }

    lines = [
        f"DRC status: {status}",
        f"Source: {payload['source']} (KiCad {payload['kicad_version']})",
        (
            f"Errors: {len(errors)}, Warnings: {len(warnings)}, "
            f"Unconnected: {len(unconnected)}, Parity: {len(parity)}, "
            f"Exclusions: {len(exclusions)}"
        ),
    ]
    for item in errors + unconnected + parity + ([] if args.allow_warnings else warnings):
        lines.append(f"  [{item['severity']}] {item['type']}: {item['description']}")

    emit(payload, args.json, lines)
    return 1 if failed else 0


# ---------------------------------------------------------------------------
# Subcommand: netlist-check
# ---------------------------------------------------------------------------


def cmd_netlist_check(args: argparse.Namespace) -> int:
    """Compare a KiCad XML netlist with a JSON expectations file."""
    netlist_path = Path(args.netlist)
    expect_path = Path(args.expect)

    if not netlist_path.is_file():
        raise ValueError(f"Netlist file not found: {netlist_path}")
    expect = load_json_file(expect_path)

    try:
        tree = ET.parse(netlist_path)
    except ET.ParseError as err:
        raise ValueError(f"Cannot parse XML netlist {netlist_path}: {err}") from err

    root = tree.getroot()

    # Read component values from components/comp.
    comp_values: dict[str, str] = {}
    for comp in root.findall("./components/comp"):
        ref = comp.attrib.get("ref", "")
        val_el = comp.find("value")
        if ref:
            comp_values[ref] = (val_el.text or "").strip() if val_el is not None else ""

    # Read net-to-nodes and (ref, pin)-to-net mappings.
    pin_to_net: dict[tuple[str, str], str] = {}
    net_to_nodes: dict[str, list[tuple[str, str]]] = {}
    for net_el in root.findall("./nets/net"):
        net_name = net_el.attrib.get("name", "")
        nodes: list[tuple[str, str]] = []
        for node_el in net_el.findall("node"):
            ref = node_el.attrib.get("ref", "")
            pin = node_el.attrib.get("pin", "")
            if ref and pin:
                nodes.append((ref, pin))
                pin_to_net[(ref, pin)] = net_name
        net_to_nodes[net_name] = nodes

    findings: list[dict[str, Any]] = []

    for rule in expect.get("pin_nets", []) or []:
        ref = str(rule["ref"])
        pin = str(rule["pin"])
        wanted = str(rule["net"])
        measured = pin_to_net.get((ref, pin))
        if measured != wanted:
            findings.append({
                "kind": "pin_net_mismatch",
                "ref": ref,
                "pin": pin,
                "expected": wanted,
                "measured": measured,
            })

    for net_name in expect.get("required_nets", []) or []:
        nodes = net_to_nodes.get(net_name)
        if not nodes:
            findings.append({
                "kind": "required_net_missing",
                "net": net_name,
            })
        elif len(nodes) < 2:
            findings.append({
                "kind": "required_net_single_pin",
                "net": net_name,
                "nodes": [f"{r}.{p}" for r, p in nodes],
            })

    for rule in expect.get("component_values", []) or []:
        ref = str(rule["ref"])
        wanted = str(rule["value"])
        measured = comp_values.get(ref)
        if measured != wanted:
            findings.append({
                "kind": "component_value_mismatch",
                "ref": ref,
                "expected": wanted,
                "measured": measured,
            })

    if expect.get("forbidden_single_pin_nets", False):
        for net_name, nodes in sorted(net_to_nodes.items()):
            if net_name.startswith("unconnected-"):
                continue
            if len(nodes) == 1:
                findings.append({
                    "kind": "single_pin_net",
                    "net": net_name,
                    "nodes": [f"{r}.{p}" for r, p in nodes],
                })

    status = "fail" if findings else "pass"
    payload = {
        "command": "netlist-check",
        "status": status,
        "netlist": str(netlist_path),
        "expect": str(expect_path),
        "summary": {
            "components": len(comp_values),
            "nets": len(net_to_nodes),
            "findings": len(findings),
        },
        "findings": findings,
    }

    lines = [
        f"Netlist check status: {status}",
        f"Components: {len(comp_values)}, Nets: {len(net_to_nodes)}, Findings: {len(findings)}",
    ]
    for f in findings:
        lines.append(f"  [{f['kind']}] {json.dumps(f, sort_keys=True)}")

    emit(payload, args.json, lines)
    return 1 if findings else 0


# ---------------------------------------------------------------------------
# Subcommand: dft-check
# ---------------------------------------------------------------------------


def is_test_point_footprint(fp_name: str, ref: str) -> bool:
    """Return True if a footprint name or reference indicates a test point."""
    if re.match(r"^TP\d+", ref, re.IGNORECASE):
        return True
    lower = fp_name.lower()
    return "testpoint" in lower or "test_point" in lower


def extract_footprint_ref(fp_node: list[Any]) -> str:
    """Read the Reference string from KiCad 6/7/8/9/10 footprint S-expressions."""
    for prop in child_lists(fp_node, "property"):
        if len(prop) >= 3 and prop[1] == "Reference":
            return str(prop[2])
    for fp_text in child_lists(fp_node, "fp_text"):
        if len(fp_text) >= 3 and fp_text[1] == "reference":
            return str(fp_text[2])
    return ""


def cmd_dft_check(args: argparse.Namespace) -> int:
    """Measure DFT test-point coverage and pad dimensions on a .kicad_pcb file."""
    board_path = Path(args.board)
    if not board_path.is_file():
        raise ValueError(f"Board file not found: {board_path}")
    if args.min_pad_mm <= 0:
        raise ValueError("--min-pad-mm must be greater than zero.")

    raw = board_path.read_text(encoding="utf-8")
    parsed = parse_sexp(raw)
    if not parsed or not isinstance(parsed[0], list) or parsed[0][0] != "kicad_pcb":
        raise ValueError(f"File is not a KiCad PCB S-expression: {board_path}")

    board = parsed[0]

    # Collect declared nets (skip net 0 and unconnected nets).
    all_nets: set[str] = set()
    for net_node in child_lists(board, "net"):
        if len(net_node) >= 3:
            net_name = str(net_node[2])
            if net_name and not net_name.startswith("unconnected-"):
                all_nets.add(net_name)

    # Scan footprints for test points and their pads.
    test_points: list[dict[str, Any]] = []
    covered_nets: set[str] = set()
    undersized: list[dict[str, Any]] = []

    for fp in child_lists(board, "footprint"):
        fp_name = str(fp[1]) if len(fp) >= 2 else ""
        ref = extract_footprint_ref(fp)
        if not is_test_point_footprint(fp_name, ref):
            continue
        for pad in child_lists(fp, "pad"):
            pad_num = str(pad[1]) if len(pad) >= 2 else ""
            net_node = first_child(pad, "net")
            net_name = str(net_node[2]) if net_node and len(net_node) >= 3 else ""
            size_node = first_child(pad, "size")
            width_mm = float(size_node[1]) if size_node and len(size_node) >= 3 else 0.0
            height_mm = float(size_node[2]) if size_node and len(size_node) >= 3 else 0.0
            min_dim = min(width_mm, height_mm)
            ok_pad = min_dim >= args.min_pad_mm
            tp_info = {
                "ref": ref or fp_name,
                "pad": pad_num,
                "footprint": fp_name,
                "net": net_name,
                "width_mm": width_mm,
                "height_mm": height_mm,
                "min_dimension_mm": min_dim,
                "pad_ok": ok_pad,
            }
            test_points.append(tp_info)
            if net_name:
                covered_nets.add(net_name)
            if not ok_pad:
                undersized.append(tp_info)

    target_nets = sorted(set(args.nets)) if args.nets else sorted(all_nets)
    missing_nets = [n for n in target_nets if n not in covered_nets]
    covered_count = len(target_nets) - len(missing_nets)
    coverage_pct = (100.0 * covered_count / len(target_nets)) if target_nets else 100.0

    failed = bool(missing_nets) or bool(undersized)
    status = "fail" if failed else "pass"

    payload = {
        "command": "dft-check",
        "status": status,
        "board": str(board_path),
        "min_pad_mm": args.min_pad_mm,
        "summary": {
            "target_nets": len(target_nets),
            "covered_nets": covered_count,
            "coverage_percent": round(coverage_pct, 2),
            "test_point_pads": len(test_points),
            "undersized_pads": len(undersized),
        },
        "missing_nets": missing_nets,
        "undersized_pads": undersized,
        "test_points": test_points,
    }

    lines = [
        f"DFT check status: {status}",
        f"Target nets: {len(target_nets)}, Covered: {covered_count} ({coverage_pct:.1f}%)",
        f"Test-point pads: {len(test_points)}, Undersized (< {args.min_pad_mm} mm): {len(undersized)}",
    ]
    if missing_nets:
        lines.append("  Nets with no test point: " + ", ".join(missing_nets))
    for tp in undersized:
        lines.append(
            f"  Undersized pad: {tp['ref']}.{tp['pad']} ({tp['net']}) "
            f"{tp['width_mm']}x{tp['height_mm']} mm"
        )

    emit(payload, args.json, lines)
    return 1 if failed else 0


# ---------------------------------------------------------------------------
# Subcommand: trace-current
# ---------------------------------------------------------------------------


def cmd_trace_current(args: argparse.Namespace) -> int:
    """Calculate minimum trace width for current capacity (IPC-2221 baseline)."""
    if args.current_a <= 0:
        raise ValueError("--current-a must be greater than zero.")
    if args.copper_oz <= 0:
        raise ValueError("--copper-oz must be greater than zero.")
    if args.temp_rise_c <= 0:
        raise ValueError("--temp-rise-c must be greater than zero.")
    if args.width_mm is not None and args.width_mm <= 0:
        raise ValueError("--width-mm must be greater than zero.")

    # IPC-2221 empirical constants: I = k * (dT^0.44) * (A^0.725)
    # where A is cross-sectional area in mil^2.
    k = 0.024 if args.internal else 0.048
    area_mil2 = (args.current_a / (k * (args.temp_rise_c ** 0.44))) ** (1.0 / 0.725)
    thickness_mil = args.copper_oz * 1.378  # 1 oz/ft^2 = 35 um = 1.378 mil
    min_width_mil = area_mil2 / thickness_mil
    min_width_mm = min_width_mil * 0.0254

    status = "pass"
    margin_mm = None
    if args.width_mm is not None:
        margin_mm = args.width_mm - min_width_mm
        if margin_mm < 0:
            status = "fail"

    payload = {
        "command": "trace-current",
        "status": status,
        "model": "IPC-2221 conservative baseline (use IPC-2152 for plane-assisted thermal refinement)",
        "inputs": {
            "current_a": args.current_a,
            "copper_oz": args.copper_oz,
            "temp_rise_c": args.temp_rise_c,
            "layer": "internal" if args.internal else "external",
            "width_mm": args.width_mm,
        },
        "results": {
            "min_area_mil2": round(area_mil2, 3),
            "copper_thickness_mil": round(thickness_mil, 3),
            "min_width_mil": round(min_width_mil, 3),
            "min_width_mm": round(min_width_mm, 4),
            "margin_mm": round(margin_mm, 4) if margin_mm is not None else None,
        },
    }

    lines = [
        f"Trace current status: {status}",
        (
            f"Inputs: {args.current_a} A, {args.copper_oz} oz copper, "
            f"{args.temp_rise_c} C rise, {'internal' if args.internal else 'external'} layer"
        ),
        f"Minimum width (IPC-2221): {min_width_mm:.4f} mm ({min_width_mil:.2f} mil)",
    ]
    if args.width_mm is not None:
        lines.append(f"Board trace width: {args.width_mm:.4f} mm (margin: {margin_mm:+.4f} mm)")

    emit(payload, args.json, lines)
    return 1 if status == "fail" else 0


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pcb_review.py",
        description="Automated PCB test and design review helper.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_erc = sub.add_parser("erc-summary", help="Summarize a KiCad JSON ERC report.")
    p_erc.add_argument("--report", required=True, help="Path to the JSON ERC report.")
    p_erc.add_argument("--allow-warnings", action="store_true", help="Exit 0 when only warnings occur.")
    p_erc.add_argument("--json", action="store_true", help="Print JSON output.")
    p_erc.set_defaults(func=cmd_erc_summary)

    p_drc = sub.add_parser("drc-summary", help="Summarize a KiCad JSON DRC report.")
    p_drc.add_argument("--report", required=True, help="Path to the JSON DRC report.")
    p_drc.add_argument("--allow-warnings", action="store_true", help="Exit 0 when only warnings occur.")
    p_drc.add_argument("--json", action="store_true", help="Print JSON output.")
    p_drc.set_defaults(func=cmd_drc_summary)

    p_net = sub.add_parser("netlist-check", help="Compare a KiCad XML netlist with expectations.")
    p_net.add_argument("--netlist", required=True, help="Path to the KiCad XML netlist.")
    p_net.add_argument("--expect", required=True, help="Path to the JSON expectations file.")
    p_net.add_argument("--json", action="store_true", help="Print JSON output.")
    p_net.set_defaults(func=cmd_netlist_check)

    p_dft = sub.add_parser("dft-check", help="Measure DFT test-point coverage on a .kicad_pcb file.")
    p_dft.add_argument("--board", required=True, help="Path to the .kicad_pcb file.")
    p_dft.add_argument("--min-pad-mm", type=float, default=0.8, help="Minimum test-point pad dimension in mm.")
    p_dft.add_argument("--nets", nargs="*", help="Optional list of required net names to examine.")
    p_dft.add_argument("--json", action="store_true", help="Print JSON output.")
    p_dft.set_defaults(func=cmd_dft_check)

    p_cur = sub.add_parser("trace-current", help="Calculate minimum trace width for a current.")
    p_cur.add_argument("--current-a", type=float, required=True, help="Continuous current in amperes.")
    p_cur.add_argument("--copper-oz", type=float, default=1.0, help="Copper weight in oz/ft^2.")
    p_cur.add_argument("--temp-rise-c", type=float, default=10.0, help="Allowed temperature rise in degrees C.")
    p_cur.add_argument("--internal", action="store_true", help="Use the internal-layer constant.")
    p_cur.add_argument("--width-mm", type=float, default=None, help="Optional board trace width in mm to compare.")
    p_cur.add_argument("--json", action="store_true", help="Print JSON output.")
    p_cur.set_defaults(func=cmd_trace_current)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
        return args.func(args)
    except ValueError as err:
        print(f"Error: {err}", file=sys.stderr)
        return 2
    except KeyError as err:
        print(f"Error: Missing required key {err} in input file.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
