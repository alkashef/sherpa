"""Fixtures shared by the tests."""

import os
from pathlib import Path

import pytest
from build_instance import optional_flags
from helpers import Sandbox, build, make_sandbox

# A run of scripts/milestones-runner.py sets these variables. A test that reads one of them would
# see the run of this repository, and not its own project.
for name in [name for name in os.environ if name.startswith("SHERPA_")]:
    del os.environ[name]


@pytest.fixture
def sandbox(tmp_path: Path) -> Sandbox:
    """An empty project folder with a bare remote, an isolated git config, and the fake gh."""
    return make_sandbox(tmp_path)


@pytest.fixture
def full_build(tmp_path: Path) -> Path:
    """A project built with every module turned on."""
    target = tmp_path / "full"
    result = build(target, "--with", *sorted(optional_flags()), "--purpose", "Tests everything")
    assert result.returncode == 0, result.stderr
    return target
