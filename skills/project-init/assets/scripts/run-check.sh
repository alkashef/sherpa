#!/bin/sh
# Runs scripts/check.py of the project {{PROJECT_NAME}} with the first Python 3.12 or later of
# `python3`, `python` and `py -3` (DEC-001). The git pre-commit hook (.githooks/pre-commit) and the
# Claude Code hooks in .claude/settings.json call it. Its arguments go to check.py.

root=$(cd "$(dirname "$0")/.." && pwd)
name="{{PROJECT_NAME}}"

# Before an edit, start no Python when the runner does not work, or for a session of the runner.
if [ "$1" = "--before-edit" ]; then
  lock="$root/.claude/logs/runner.lock"
  [ -f "$lock" ] || exit 0
  [ -n "$SHERPA_RUNNER" ] && [ "$SHERPA_RUNNER" = "$(tr -d '\r\n' < "$lock")" ] && exit 0
fi

new_enough='import sys; sys.exit(sys.version_info < (3, 12))'
for python in "python3" "python" "py -3"; do
  # $python has no quotes, so that `py -3` is a program and its option.
  if $python -c "$new_enough" >/dev/null 2>&1; then
    exec $python "$root/scripts/check.py" "$@"
  fi
done

# Around an edit, say nothing: the pre-commit hook reports it.
[ "$1" = "--edited" ] || [ "$1" = "--before-edit" ] && exit 0
echo "No Python 3.12 or later is on the PATH for the checks of $name. Install it (README)." >&2
exit 2
