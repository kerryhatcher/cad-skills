#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Flatten a derived KiCad symbol so it has no extends clause and is ready for lib_symbols.

  uv run scripts/sym_flatten.py --lib FILE --symbol NAME [--nickname LIB]

Exit status:
  2  Incorrect invocation or missing input file (cli.input_missing).
  1  Missing symbol, missing parent, extends cycle or invalid library (sym.*).
  0  Flattened symbol written to standard output.
"""

from __future__ import annotations

import argparse
import copy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sexp  # noqa: E402


class FlattenError(Exception):
    """A stop with a stable finding code, a message and an exit status."""

    def __init__(self, code: str, message: str, status: int = 1):
        super().__init__(message)
        self.code = code
        self.status = status


def _quote(text: str) -> str:
    escaped = text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "\\r")
    return f'"{escaped}"'


def _format_atom(atom) -> str:
    if isinstance(atom, sexp.Quoted):
        return _quote(str(atom))
    return str(atom)


def format_sexp(node, indent: int = 0) -> str:
    """Format an S-expression tree as readable KiCad text."""
    if not isinstance(node, list):
        return _format_atom(node)
    if not node:
        return "()"
    has_nested = any(isinstance(c, list) for c in node)
    if not has_nested:
        return "(" + " ".join(_format_atom(c) for c in node) + ")"
    pad = "\t" * indent
    child_pad = "\t" * (indent + 1)
    head = [_format_atom(node[0])]
    idx = 1
    while idx < len(node) and not isinstance(node[idx], list):
        head.append(_format_atom(node[idx]))
        idx += 1
    lines = ["(" + " ".join(head)]
    for child in node[idx:]:
        lines.append(child_pad + format_sexp(child, indent + 1))
    lines.append(pad + ")")
    return "\n".join(lines)


def _rename_unit(unit_node: list, old_bases: list[str], new_base: str) -> list:
    """Rename a child unit symbol from any ancestor base name to the target symbol name."""
    cloned = copy.deepcopy(unit_node)
    if len(cloned) >= 2:
        unit_name = str(cloned[1])
        for old_base in old_bases:
            prefix = old_base + "_"
            if unit_name.startswith(prefix):
                cloned[1] = sexp.Quoted(new_base + "_" + unit_name[len(prefix):])
                break
    return cloned


def flatten_symbol_tree(lib_text: str, name: str, nickname: str | None = None) -> list:
    """Resolve the extends chain of `name` in `lib_text` and return one flat symbol S-expression list."""
    try:
        tree = sexp.parse(lib_text)
    except Exception as err:
        raise FlattenError("sym.library_invalid", f"Cannot parse symbol library: {err}", 1)
    if not isinstance(tree, list) or not tree or str(tree[0]) != "kicad_symbol_lib":
        raise FlattenError("sym.library_invalid", "The input file is not a kicad_symbol_lib.", 1)

    symbols: dict[str, list] = {}
    for sym in sexp.children(tree, "symbol"):
        if len(sym) >= 2:
            symbols[str(sym[1])] = sym

    if name not in symbols:
        raise FlattenError("sym.not_found", f"The symbol {name!r} is not in the library.", 1)

    chain: list[tuple[str, list]] = []
    seen: set[str] = set()
    cur = name
    while True:
        if cur in seen:
            raise FlattenError("sym.extends_cycle", f"The extends chain has a cycle at {cur!r}.", 1)
        seen.add(cur)
        node = symbols[cur]
        chain.append((cur, node))
        ext = sexp.child(node, "extends")
        if ext is None or len(ext) < 2:
            break
        parent = str(ext[1])
        if parent not in symbols:
            raise FlattenError("sym.parent_missing",
                               f"The symbol {cur!r} extends {parent!r}, which is not in the library.", 1)
        cur = parent

    # Merge from root ancestor down to the requested child symbol.
    chain.reverse()
    ancestor_names = [sym_name for sym_name, _ in chain]
    header_order: list[str] = []
    header_items: dict[str, list] = {}
    prop_order: list[str] = []
    prop_items: dict[str, list] = {}
    unit_order: list[str] = []
    unit_items: dict[str, list] = {}
    embedded_fonts: list | None = None

    for sym_name, node in chain:
        for item in node[2:]:
            if not isinstance(item, list) or not item:
                continue
            tag = str(item[0])
            if tag == "extends":
                continue
            if tag == "property" and len(item) >= 3:
                key = str(item[1])
                if key not in prop_items:
                    prop_order.append(key)
                prop_items[key] = copy.deepcopy(item)
            elif tag == "symbol" and len(item) >= 2:
                renamed = _rename_unit(item, ancestor_names, name)
                unit_key = str(renamed[1])
                if unit_key not in unit_items:
                    unit_order.append(unit_key)
                unit_items[unit_key] = renamed
            elif tag == "embedded_fonts":
                embedded_fonts = copy.deepcopy(item)
            else:
                if tag not in header_items:
                    header_order.append(tag)
                header_items[tag] = copy.deepcopy(item)

    out_name = f"{nickname}:{name}" if nickname else name
    result: list = ["symbol", sexp.Quoted(out_name)]
    for tag in header_order:
        result.append(header_items[tag])
    for key in prop_order:
        result.append(prop_items[key])
    for unit_key in unit_order:
        result.append(unit_items[unit_key])
    if embedded_fonts is not None:
        result.append(embedded_fonts)
    return result


def flatten_symbol(lib_text: str, name: str, nickname: str | None = None) -> str:
    """Resolve the extends chain of `name` in `lib_text` and return formatted KiCad S-expression text."""
    return format_sexp(flatten_symbol_tree(lib_text, name, nickname=nickname)) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="sym_flatten.py",
                                     description="Flatten a derived KiCad symbol for lib_symbols.")
    parser.add_argument("--lib", required=True, help="path to the .kicad_sym library file")
    parser.add_argument("--symbol", required=True, help="name of the symbol in the library")
    parser.add_argument("--nickname", default=None, help="library nickname prefix for lib_symbols (for example 74xx)")
    args = parser.parse_args(argv)
    lib_path = Path(args.lib)
    if not lib_path.is_file():
        print(f"cli.input_missing: {lib_path}: The library file is not present.", file=sys.stderr)
        return 2
    try:
        text = lib_path.read_text(encoding="utf-8")
        sys.stdout.write(flatten_symbol(text, args.symbol, nickname=args.nickname))
        return 0
    except FlattenError as err:
        print(f"{err.code}: {err}", file=sys.stderr)
        return err.status
    except OSError as err:
        print(f"cli.input_missing: {lib_path}: {err}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
