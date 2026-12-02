#!/usr/bin/env bash
# Tell the agent where the plugin files are.
# The skill documents show paths such as skills/NAME/scripts/FILE.py.
# These paths are relative to the root of the plugin, not to the project of the user.
set -eu

if [ -n "${CLAUDE_PLUGIN_ROOT:-}" ]; then
  root="${CLAUDE_PLUGIN_ROOT}"
else
  root="$(cd -L "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -L)"
fi

context="The cad-skills plugin is installed at ${root}. The skill documents show script paths such as skills/NAME/scripts/FILE.py. Resolve these paths against ${root}, not against the current directory. Run all Python with uv."

# Write JSON with escaped control characters such as tabs, form feeds or newlines.
if command -v uv >/dev/null 2>&1; then
  uv run --no-project --no-config --offline python -c 'import json, sys; print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": sys.argv[1]}}))' "$context"
elif command -v jq >/dev/null 2>&1; then
  jq -cn --arg ctx "$context" '{hookSpecificOutput:{hookEventName:"SessionStart",additionalContext:$ctx}}'
elif command -v python3 >/dev/null 2>&1; then
  python3 -c 'import json, sys; print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": sys.argv[1]}}))' "$context"
else
  printf 'session-start.sh: uv, jq or python3 is necessary to write JSON.\n' >&2
  exit 1
fi
