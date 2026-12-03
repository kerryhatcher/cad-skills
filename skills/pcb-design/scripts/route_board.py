#!/usr/bin/env python3
"""Container worker for pcb.py route.

This script runs inside the runtime container with no network and no display.
It exports a Specctra DSN file, runs freerouting-cli with analytics disabled,
imports the SES file through pcbnew and saves the staged board.
The host controller compares the complete board before it publishes any byte.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path


def emit(payload: dict, exit_code: int) -> int:
    print(json.dumps(payload, sort_keys=True))
    return exit_code


def tail(text: str, limit: int = 2000) -> str:
    text = text.strip()
    return text[-limit:] if len(text) > limit else text


def main(argv: list[str]) -> int:
    if len(argv) != 4:
        return emit({"ok": False, "code": "route.args_invalid",
                     "message": "Give board_path, max_passes and timeout_sec."}, 2)
    board_path = Path(argv[1])
    try:
        max_passes = int(argv[2])
        timeout_sec = int(argv[3])
    except ValueError:
        return emit({"ok": False, "code": "route.args_invalid",
                     "message": "max_passes and timeout_sec must be integers."}, 2)
    if max_passes < 1 or timeout_sec < 1:
        return emit({"ok": False, "code": "route.args_invalid",
                     "message": "max_passes and timeout_sec must be positive integers."}, 2)

    os.environ.pop("DISPLAY", None)
    try:
        import pcbnew  # noqa: PLC0415
    except ImportError as err:
        return emit({"ok": False, "code": "tool.route_failed",
                     "message": f"Cannot import pcbnew: {err}"}, 3)

    dsn_path = board_path.parent / ".route.dsn"
    ses_path = board_path.parent / ".route.ses"
    dsn_path.unlink(missing_ok=True)
    ses_path.unlink(missing_ok=True)

    try:
        board = pcbnew.LoadBoard(str(board_path))
    except Exception as err:  # noqa: BLE001
        return emit({"ok": False, "code": "tool.route_failed",
                     "message": f"Cannot load board: {err}"}, 3)

    try:
        exported = bool(pcbnew.ExportSpecctraDSN(board, str(dsn_path)))
    except Exception as err:  # noqa: BLE001
        return emit({"ok": False, "code": "route.dsn_failed",
                     "message": f"ExportSpecctraDSN failed: {err}"}, 1)
    if not exported or not dsn_path.is_file() or dsn_path.stat().st_size == 0:
        return emit({"ok": False, "code": "route.dsn_failed",
                     "message": "ExportSpecctraDSN produced no Specctra DSN file."}, 1)

    fr_argv = [
        "freerouting-cli",
        "--gui.enabled=false",
        "--usage_and_diagnostic_data.disable_analytics=true",
        "-de", str(dsn_path),
        "-do", str(ses_path),
        "-mp", str(max_passes),
        "-mt", "2",
    ]
    try:
        proc = subprocess.run(fr_argv, capture_output=True, text=True, timeout=timeout_sec)
    except FileNotFoundError:
        dsn_path.unlink(missing_ok=True)
        return emit({"ok": False, "code": "runtime.tool_missing",
                     "message": "freerouting-cli is not present in the runtime image."}, 3)
    except subprocess.TimeoutExpired as err:
        dsn_path.unlink(missing_ok=True)
        ses_path.unlink(missing_ok=True)
        out_txt = err.stdout.decode("utf-8", errors="replace") if isinstance(err.stdout, bytes) else (err.stdout or "")
        err_txt = err.stderr.decode("utf-8", errors="replace") if isinstance(err.stderr, bytes) else (err.stderr or "")
        return emit({
            "ok": False,
            "code": "route.timeout",
            "timed_out": True,
            "message": f"Freerouting did not finish in {timeout_sec} s. The input board is unchanged.",
            "log_tail": tail(out_txt + "\n" + err_txt),
        }, 1)

    log_text = tail((proc.stdout or "") + "\n" + (proc.stderr or ""))
    if not ses_path.is_file() or ses_path.stat().st_size == 0:
        dsn_path.unlink(missing_ok=True)
        return emit({
            "ok": False,
            "code": "route.ses_failed",
            "freerouting_exit": proc.returncode,
            "message": "Freerouting produced no SES file. The input board is unchanged.",
            "log_tail": log_text,
        }, 1)
    ses_bytes = ses_path.stat().st_size

    try:
        imported = bool(pcbnew.ImportSpecctraSES(board, str(ses_path)))
    except Exception as err:  # noqa: BLE001
        dsn_path.unlink(missing_ok=True)
        ses_path.unlink(missing_ok=True)
        return emit({
            "ok": False,
            "code": "route.ses_failed",
            "freerouting_exit": proc.returncode,
            "ses_bytes": ses_bytes,
            "message": f"ImportSpecctraSES failed: {err}",
            "log_tail": log_text,
        }, 1)
    if not imported:
        dsn_path.unlink(missing_ok=True)
        ses_path.unlink(missing_ok=True)
        return emit({
            "ok": False,
            "code": "route.ses_failed",
            "freerouting_exit": proc.returncode,
            "ses_bytes": ses_bytes,
            "message": "ImportSpecctraSES returned False. The input board is unchanged.",
            "log_tail": log_text,
        }, 1)

    try:
        board.Save(str(board_path))
    except Exception as err:  # noqa: BLE001
        return emit({"ok": False, "code": "tool.route_failed",
                     "message": f"Cannot save routed board: {err}"}, 3)
    finally:
        dsn_path.unlink(missing_ok=True)
        ses_path.unlink(missing_ok=True)

    return emit({
        "ok": True,
        "freerouting_exit": proc.returncode,
        "ses_bytes": ses_bytes,
        "imported": True,
        "log_tail": log_text,
    }, 0)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
