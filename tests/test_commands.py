"""Tests of sherpa/commands.py: one command with a time limit (CMD-001, EX-005)."""

import sys
import threading
from pathlib import Path

from helpers import child_of

from sherpa.commands import Done, run

LIMIT = 1.0  # seconds: the time limit of the command
NEVER = 30  # seconds: the sleep of a process that the limit must stop

# A command that starts a child that never ends, writes the ID of the child, and then waits too.
PARENT = f"""
import subprocess, sys, time
from pathlib import Path
child = subprocess.Popen([sys.executable, "-S", "-c", "import time; time.sleep({NEVER})"])
Path("child.pid").write_text(str(child.pid), encoding="utf-8")
print("child started", flush=True)
time.sleep({NEVER})
"""

# A command that starts a child that never ends and holds the output of the command, writes the ID
# of the child, and ends when the test has opened the child (the file go), before the time limit.
LEAVER = f"""
import subprocess, sys, time
from pathlib import Path
code = "import time; time.sleep({NEVER})"
child = subprocess.Popen([sys.executable, "-S", "-c", code], stdout=sys.stdout, stderr=sys.stderr)
Path("child.pid").write_text(str(child.pid), encoding="utf-8")
print("child started", flush=True)
end = time.monotonic() + {NEVER}
while not Path("go").is_file() and time.monotonic() < end:
    time.sleep(0.01)
"""
LEAVER_LIMIT = 3.0  # seconds: the parent ends well before this limit, and its child does not

# A command that shows its folder and its extra setting, and ends with the exit code 3.
SHOW = """
import os, sys
from pathlib import Path
text = os.getcwd() + "\\n" + os.environ.get("PROBE_VALUE", "")
Path("where.txt").write_text(text, encoding="utf-8")
print("done", flush=True)
sys.exit(3)
"""


def test_cmd_001_run_stops_the_tree_at_the_time_limit(tmp_path: Path) -> None:
    """EX-005: a command starts a child that never ends, and the child is gone after the limit."""
    (tmp_path / "parent.py").write_text(PARENT, encoding="utf-8")
    command = f'"{sys.executable}" -S "{tmp_path / "parent.py"}"'
    results: list[Done] = []
    worker = threading.Thread(target=lambda: results.append(run(command, tmp_path, LIMIT)))
    worker.daemon = True
    worker.start()

    with child_of(tmp_path / "child.pid", worker) as child:
        worker.join(timeout=NEVER / 2)
        assert not worker.is_alive(), "run did not return at the time limit"
        assert child.ended(seconds=1.0), "the child process exists after the time limit"

    [done] = results
    assert done.timed_out
    assert LIMIT * 0.9 <= done.seconds < NEVER / 2


def test_cmd_001_run_stops_the_child_of_a_parent_that_ended(tmp_path: Path) -> None:
    """EX-005: the parent ends before the limit, but its child never ends and holds the output.

    The child must not exist when run returns: stopping the tree by the ID of the parent that
    ended does not find the child.
    """
    (tmp_path / "leaver.py").write_text(LEAVER, encoding="utf-8")
    command = f'"{sys.executable}" -S "{tmp_path / "leaver.py"}"'
    results: list[Done] = []
    worker = threading.Thread(target=lambda: results.append(run(command, tmp_path, LEAVER_LIMIT)))
    worker.daemon = True
    worker.start()

    with child_of(tmp_path / "child.pid", worker) as child:
        (tmp_path / "go").write_text("", encoding="utf-8")  # the parent ends now
        worker.join(timeout=NEVER / 2)
        assert not worker.is_alive(), "run did not return at the time limit"
        assert child.ended(seconds=1.0), "the child process exists after the time limit"

    [done] = results
    assert done.seconds < NEVER / 2


def test_cmd_001_run_in_a_folder_with_a_space_and_an_accent(tmp_path: Path) -> None:
    """The command runs in its folder, gets the extra setting, and gives its output and its code."""
    folder = tmp_path / "a folder é"
    folder.mkdir()
    (folder / "show.py").write_text(SHOW, encoding="utf-8")
    command = f'"{sys.executable}" "{folder / "show.py"}"'

    done = run(command, folder, 10, {"PROBE_VALUE": "café ü"})

    assert (done.code, done.timed_out) == (3, False)
    assert "done" in done.output
    assert done.seconds < 10
    where = folder / "where.txt"
    assert where.is_file()
    cwd, value = where.read_text(encoding="utf-8").split("\n")
    assert Path(cwd).samefile(folder)
    assert value == "café ü"
