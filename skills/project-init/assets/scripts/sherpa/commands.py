"""Run one command with a time limit, and stop its whole process tree at the limit (CMD-001).

The command is one text, such as a command of the Tools table. It runs with no shell: on Windows,
the system splits the text, and on the other systems `shlex` splits it. This module imports no
other module of Sherpa.

On Windows, the command runs in a job of the system: a process that it starts goes into the job too,
and stays in it when its parent ends. So a stop of the job reaches a child of a parent that ended,
which `taskkill /T` does not find (EX-005). `Background` runs a command while its caller works,
such as the start of a package, and stops its tree at the end (DEC-106).

S603 is ignored on the two calls of `subprocess` on purpose: this module exists to run the
commands of the project, and no command goes through a shell.
"""

import contextlib
import ctypes
import functools
import os
import shlex
import subprocess
import sys
import threading
import time
from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import IO, Final

KILL_WAIT_SECONDS: Final = 10.0  # the wait for the output after the tree is stopped
KILLED: Final = 9
KEPT_LINES: Final = 1000  # the last lines of the output of a `Background` that stay in memory
NO_CODE: Final = -1  # the exit code when the process did not end after the stop
PROCESS_JOIN: Final = 0x0100 | 0x0001  # PROCESS_SET_QUOTA and PROCESS_TERMINATE: what a job needs


@dataclass(frozen=True)
class Done:
    """The end of a command: its exit code, its output, its seconds, and if the limit stopped it."""

    code: int
    output: str
    seconds: float
    timed_out: bool


@functools.cache
def _kernel() -> ctypes.CDLL:
    """Return kernel32 of Windows, with the types of the calls that a job needs."""
    if sys.platform == "win32":
        kernel = ctypes.WinDLL("kernel32")
        handle, number = ctypes.c_void_p, ctypes.c_ulong
        kernel.CreateJobObjectW.argtypes = [handle, ctypes.c_wchar_p]
        kernel.CreateJobObjectW.restype = handle
        kernel.OpenProcess.argtypes = [number, ctypes.c_int, number]
        kernel.OpenProcess.restype = handle
        kernel.AssignProcessToJobObject.argtypes = [handle, handle]
        kernel.TerminateJobObject.argtypes = [handle, ctypes.c_uint]
        kernel.CloseHandle.argtypes = [handle]
        return kernel
    else:  # with this form, the type checker finds no unreachable line on each system
        raise OSError("A job of the system exists only on Windows.")


def _join_job(process: subprocess.Popen[str]) -> int | None:
    """On Windows, put the process into a new job, and return the handle of the job.

    A child that the process starts before it joins is not in the job, but `taskkill /T` reaches it
    while its parent works.

    Returns:
        The handle of the job, or None on the other systems or if the system refuses the job.
    """
    if sys.platform == "win32":
        kernel = _kernel()
        job = kernel.CreateJobObjectW(None, None)
        handle = kernel.OpenProcess(PROCESS_JOIN, False, process.pid)
        joined = bool(job and handle and kernel.AssignProcessToJobObject(job, handle))
        if handle:
            kernel.CloseHandle(handle)
        if job and not joined:
            kernel.CloseHandle(job)
        return int(job) if joined else None
    else:  # with this form, the type checker finds no unreachable line on each system
        return None


def stop_tree(process: subprocess.Popen[str], job: int | None = None) -> None:
    """Stop a process and each process that it started.

    On Windows, a stop of the process alone leaves its children, which hold its output open, so a
    read of the output waits until they end (a session of a real run went on 49 minutes after its
    limit of 90). `taskkill /T` comes first, while the process works: it stops its tree, also a
    child that started before the join. Then the stop of the job reaches each process in it, also
    a child of a parent that ended.
    """
    if sys.platform == "win32":
        taskkill = Path(os.environ.get("SYSTEMROOT", r"C:\Windows")) / "System32" / "taskkill.exe"
        subprocess.run(
            [str(taskkill), "/T", "/F", "/PID", str(process.pid)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        if job is not None:
            _kernel().TerminateJobObject(job, KILLED)
    else:
        try:
            os.killpg(process.pid, KILLED)
        except OSError:
            process.kill()


def start(command: str, folder: Path, extra: Mapping[str, str] | None) -> subprocess.Popen[str]:
    """Start the command in the folder, with the extra settings, and its errors in its output.

    On the other systems than Windows, the command gets its own process group, so that stop_tree
    reaches its children. Windows ignores start_new_session, and taskkill /T follows the tree.
    """
    return subprocess.Popen(
        command if sys.platform == "win32" else shlex.split(command),
        cwd=folder,
        env={**os.environ, **(extra or {})},
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        start_new_session=True,
    )


def _collect(stream: IO[str], lines: list[str] | deque[str]) -> None:
    """Add each line of the output to the list when it comes, up to the end of the output."""
    for line in stream:
        lines.append(line)


def _ended(process: subprocess.Popen[str], reader: threading.Thread, seconds: float) -> bool:
    """Wait up to the seconds for the end of the process and its output. True if both ended."""
    end = time.monotonic() + seconds
    with contextlib.suppress(subprocess.TimeoutExpired):
        process.wait(timeout=seconds)
        reader.join(max(0.0, end - time.monotonic()))
    return not reader.is_alive() and process.poll() is not None


def wait(process: subprocess.Popen[str], seconds: float, job: int | None) -> tuple[str, bool]:
    """Wait for the end of the process and its output, up to the seconds, and stop its tree then.

    A thread reads the output line by line, so the output up to the stop stays, also when a
    process that holds the output does not end. `communicate` on Windows gives nothing then.

    Returns:
        The output, and True if the limit stopped the process.
    """
    lines: list[str] = []
    reader = threading.Thread(target=_collect, args=(process.stdout, lines), daemon=True)
    reader.start()
    try:
        timed_out = not _ended(process, reader, seconds)
    except KeyboardInterrupt:
        stop_tree(process, job)  # Ctrl+C stops the command with its caller
        raise
    if timed_out:
        stop_tree(process, job)
        _ended(process, reader, KILL_WAIT_SECONDS)
    if not reader.is_alive() and process.stdout is not None:
        process.stdout.close()
    return "".join(list(lines)), timed_out


def run(command: str, folder: Path, seconds: float, extra: Mapping[str, str] | None = None) -> Done:
    """Run one command in a folder, and stop it with all its child processes at the time limit.

    Args:
        command: The command, as one text.
        folder: The folder that the command runs in.
        seconds: The time limit.
        extra: Settings that the command gets in addition to the environment of this process.

    Returns:
        The exit code, the output with the errors, the seconds, and True if the limit stopped it.

    Raises:
        OSError: If the program of the command cannot start.
    """
    began = time.monotonic()
    return finish(start(command, folder, extra), seconds, began)


class Background:
    """A command that works while its caller does other work, such as the start of a server.

    The command runs as in `run`, in a job of the system on Windows. Its output is read line by
    line, so a full pipe never stops it. `stop` ends the process and each process that it started,
    also a child of a parent that ended (CMD-001).
    """

    def __init__(self, command: str, folder: Path, extra: Mapping[str, str] | None = None) -> None:
        """Start the command in the folder, with the extra settings.

        Raises:
            OSError: If the program of the command cannot start.
        """
        self.process = start(command, folder, extra)
        self.job = _join_job(self.process)
        self.lines: deque[str] = deque(maxlen=KEPT_LINES)  # a server can write for hours
        self.reader = threading.Thread(
            target=_collect, args=(self.process.stdout, self.lines), daemon=True
        )
        self.reader.start()

    def ended(self, seconds: float) -> bool:
        """Wait up to the seconds for the end of the process and its output. True if both ended."""
        return _ended(self.process, self.reader, seconds)

    def code(self) -> int:
        """Return the exit code, or NO_CODE while the process works."""
        return NO_CODE if self.process.returncode is None else self.process.returncode

    def output(self) -> str:
        """Return the last KEPT_LINES lines of the output up to now, with its errors (DEC-108)."""
        return "".join(list(self.lines))

    def stop(self) -> None:
        """Stop the process and each process that it started, and wait for the end of its output."""
        try:
            _stop_background(self.process, self.job)
            _ended(self.process, self.reader, KILL_WAIT_SECONDS)
        finally:
            if self.job is not None:
                _kernel().CloseHandle(self.job)
                self.job = None
            if not self.reader.is_alive() and self.process.stdout is not None:
                self.process.stdout.close()


def _stop_background(process: subprocess.Popen[str], job: int | None) -> None:
    """Stop the tree of a process. After its end, only the job holds the processes that it started.

    On Windows, `taskkill` does not get the ID of a process that ended: the system can give that ID
    to another process.
    """
    if sys.platform == "win32":
        if process.poll() is None:
            stop_tree(process, job)
        elif job is not None:
            _kernel().TerminateJobObject(job, KILLED)
    else:  # with this form, the type checker finds no unreachable line on each system
        stop_tree(process, job)


def finish(process: subprocess.Popen[str], seconds: float, began: float) -> Done:
    """Wait for a process that started at `began`, and stop it with its children at the limit.

    A caller that must start the process in another way, such as with a text on its standard
    input, starts it and then calls this function at once. Its output must be a pipe of text.

    Returns:
        The exit code, the output with the errors, the seconds, and True if the limit stopped it.
    """
    job = _join_job(process)
    try:
        output, timed_out = wait(process, seconds, job)
    finally:
        if job is not None:
            _kernel().CloseHandle(job)
    code = NO_CODE if process.returncode is None else process.returncode
    return Done(code, output, time.monotonic() - began, timed_out)
