#!/bin/sh
# Runs scripts/check.py of the project with the first Python 3.12 or later of `python3`, `python`
# and `py -3` (DEC-001). The git pre-commit hook (.githooks/pre-commit) and the Claude Code hooks in
# .claude/settings.json call it. Its arguments go to check.py. When the first argument is a `.py`
# file, such as scripts/sherpa/guard.py, that script runs in place of check.py, with the rest.

root=$(cd "$(dirname "$0")/.." && pwd)
script="$root/scripts/check.py"
case "$1" in
  *.py) script="$1"; shift ;;
esac

# Before a tool, start no Python when a person works and no run works: the guard permits it all.
case "$script" in
  */guard.py) [ -z "$SHERPA_ROLE" ] && [ ! -f "$root/.claude/logs/runner.lock" ] && exit 0 ;;
esac

new_enough='import sys; sys.exit(sys.version_info < (3, 12))'
for python in "python3" "python" "py -3"; do
  # $python has no quotes, so that `py -3` is a program and its option.
  if $python -c "$new_enough" >/dev/null 2>&1; then
    exec $python "$script" "$@"
  fi
done

# After an edit, say nothing: the pre-commit hook reports it. Before a tool, a person goes on, but
# the exit code 2 refuses the tool of a session of a run, because the guard cannot check it.
[ "$1" = "--edited" ] && exit 0
case "$script" in
  */guard.py) [ -z "$SHERPA_ROLE" ] && exit 0 ;;
esac
echo "No Python 3.12 or later is on the PATH for the checks of $root. Install it (README)." >&2
exit 2
