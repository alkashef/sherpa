"""Git for the runner: branches, commits, merges and worktrees.

M15 makes `worktree`: a separate, detached copy of one commit outside the project (MUT-001,
DEC-078). A mutant is always in such a worktree, never in the project, so no other check sees it.
M16 makes the rest of this module.
"""

import contextlib
import shutil
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Final

import check

WORKTREE_PREFIX: Final = "sherpa-worktree-"
WORKTREE_NAME: Final = "work"  # the worktree is a new folder below a new temporary folder


@contextlib.contextmanager
def worktree(root: Path, commit: str) -> Iterator[Path]:
    """Make a detached worktree of the commit outside the root, and give its folder.

    The folder is new, below `tempfile.gettempdir()`. At the end, also after an error, the folder
    and the record of the worktree in git go away. No branch of the root changes.

    Raises:
        check.CheckError: If git cannot make the worktree.
    """
    parent = Path(tempfile.mkdtemp(prefix=WORKTREE_PREFIX)).resolve()
    folder = parent / WORKTREE_NAME
    try:
        check.git(root, "worktree", "add", "--detach", "--quiet", str(folder), commit)
        yield folder
    finally:
        with contextlib.suppress(check.CheckError):
            check.git(root, "worktree", "remove", "--force", "--force", str(folder))
        shutil.rmtree(parent, ignore_errors=True)
        with contextlib.suppress(check.CheckError):
            check.git(root, "worktree", "prune")
