#!/usr/bin/env python3
"""Move, rotate and flip existing footprints on a saved KiCad board with pcbnew.

Worker for the container runtime. It runs with `/usr/bin/python3` on a staged copy of the board.

  python3 /worker/place_footprints.py BOARD.kicad_pcb TABLE.json

It matches each row to one footprint by reference, refuses a missing or duplicate reference,
and saves the board only when at least one footprint changes position, rotation or side.

Exit status: 0 complete, 2 missing or duplicate reference or bad input, 3 pcbnew failure.
"""

from __future__ import annotations

import json
import sys


def angle_close(a: float, b: float, tol: float = 1e-4) -> bool:
    diff = (a - b + 180.0) % 360.0 - 180.0
    return abs(diff) <= tol


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(json.dumps({"code": "place.bad_args", "message": "Give the board path and the table JSON path."}))
        return 2
    board_path, table_path = argv[1], argv[2]
    try:
        rows = json.loads(open(table_path, encoding="utf-8").read())
    except (OSError, ValueError) as err:
        print(json.dumps({"code": "place.table_invalid", "message": str(err)}))
        return 2
    try:
        import pcbnew
    except ImportError as err:
        print(json.dumps({"code": "tool.pcbnew_missing", "message": f"pcbnew is not importable: {err}"}))
        return 3
    try:
        board = pcbnew.LoadBoard(board_path)
    except Exception as err:
        print(json.dumps({"code": "tool.board_load_failed", "message": f"pcbnew cannot load the board: {err}"}))
        return 3

    by_ref: dict[str, list] = {}
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        by_ref.setdefault(ref, []).append(fp)

    table_refs = [row["ref"] for row in rows]
    dup_table = sorted({r for r in table_refs if table_refs.count(r) > 1})
    if dup_table:
        print(json.dumps({"code": "place.duplicate_ref",
                          "message": f"The placement table lists duplicate references: {', '.join(dup_table)}."}))
        return 2
    dup_board = sorted(r for r in table_refs if len(by_ref.get(r, [])) > 1)
    if dup_board:
        print(json.dumps({"code": "place.duplicate_ref",
                          "message": f"The board has duplicate footprints for references: {', '.join(dup_board)}."}))
        return 2
    missing = sorted(r for r in table_refs if r not in by_ref)
    if missing:
        print(json.dumps({"code": "place.ref_missing",
                          "message": f"References not present on the board: {', '.join(missing)}."}))
        return 2

    mm = pcbnew.ToMM
    moved: list[str] = []
    unchanged: list[str] = []
    for row in rows:
        ref = row["ref"]
        fp = by_ref[ref][0]
        target_x = float(row["x"])
        target_y = float(row["y"])
        target_rot = float(row["rotation"])
        want_bottom = row["side"] == "bottom"
        pos = fp.GetPosition()
        cur_x, cur_y = mm(pos.x), mm(pos.y)
        cur_rot = float(fp.GetOrientationDegrees())
        cur_bottom = bool(fp.IsFlipped())
        if (abs(cur_x - target_x) <= 1e-4 and abs(cur_y - target_y) <= 1e-4
                and angle_close(cur_rot, target_rot) and cur_bottom == want_bottom):
            unchanged.append(ref)
            continue
        if cur_bottom != want_bottom:
            fp.Flip(fp.GetPosition(), False)
        fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(target_x), pcbnew.FromMM(target_y)))
        fp.SetOrientationDegrees(target_rot)
        moved.append(ref)

    if moved:
        try:
            ok = pcbnew.SaveBoard(board_path, board)
        except Exception as err:
            print(json.dumps({"code": "tool.board_save_failed", "message": f"pcbnew cannot save the board: {err}"}))
            return 3
        if ok is False:
            print(json.dumps({"code": "tool.board_save_failed", "message": "pcbnew.SaveBoard returned False."}))
            return 3

    print(json.dumps({"changed": bool(moved), "moved": moved, "unchanged": unchanged}, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
