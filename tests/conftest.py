"""Fixtures shared by the tests."""

import os
from pathlib import Path

import pytest
from helpers import Sandbox, make_sandbox

# A run of scripts/milestones-runner.py sets these variables. A test that reads one of them would
# see the run of this repository, and not its own project.
for name in [name for name in os.environ if name.startswith("SHERPA_")]:
    del os.environ[name]


@pytest.fixture
def sandbox(tmp_path: Path) -> Sandbox:
    """An empty project folder with a bare remote, an isolated git config, and the fake gh."""
    return make_sandbox(tmp_path)
