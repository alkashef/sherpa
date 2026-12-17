"""Approvals of the spec and the design (M9: APPR-001 to APPR-004, DEC-006, DEC-037, DEC-042).

An approval is a row in docs/approvals.json with the SHA-256 of the document. The dashboard is
the only part that offers it: a button on the page of the document, and a POST that carries the
token of the page. The tests start the real dashboard of a new project on 127.0.0.1.

DEC-042 (the rule of the design button, from the review of M9): the page of the design offers
`Approve` only when docs/approvals.json has a row for the spec, from an earlier approval. A POST
to /approve/design with no such row gets 409, and the server writes nothing. The rule reads the
row, not `is_approved("spec")`: after an answer of the question gate changes the spec, the row
stays, and one button approves the two documents (EX-026). A spec that was never approved is
never approved by the button of the design.
"""

import contextlib
import hashlib
import html
import http.client
import inspect
import json
import re
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from helpers import IDENTITY, Sandbox, git_path, run
from spec_coverage import consistency_problems, spec_problems
from test_spec_coverage import DESIGN, NO_QUESTION, ONE_QUESTION, PLAN, spec_text

from sherpa import documents
from sherpa.documents import approve, change_since_approval, is_approved

TOKEN = re.compile(r"""name=['"]sherpa-token['"]\s+content=['"]([^'"]+)['"]""")
SPEC_LINE = "shall refuse it."
ANSWER = "shall refuse it and show the reason."


def write_text(path: Path, text: str, newline: str = "\n") -> None:
    """Write a document as bytes, so that Windows adds no CR, with the line ends of newline."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.replace("\n", newline).encode("utf-8"))


def read_text(path: Path) -> str:
    """Read a document as bytes, with its line ends as they are."""
    return path.read_bytes().decode("utf-8")


def spec_of(questions: str = NO_QUESTION) -> str:
    """Return a spec that has no problem, with the version block that the dashboard reads."""
    text = spec_text(questions=questions)
    block = "- **Name:** v1\n- **UI design:** no\n"
    text = text.replace("- **Name:** v1\n", block, 1)
    return text.replace("  - Payments.\n", "  - Payments.\n- **Out of scope:**\n  - Refunds.\n", 1)


def write_documents(root: Path, plan: str = PLAN) -> None:
    """Write a spec, a design and a plan that have no problem (SPEC-001, PLAN-003)."""
    write_text(root / "docs" / "spec.md", spec_of())
    write_text(root / "docs" / "design.md", DESIGN)
    write_text(root / "docs" / "plan.md", plan)


def sha256_of(text: str) -> str:
    """Return the SHA-256 of a text with LF line ends (DEC-037)."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def approvals_text(root: Path) -> str:
    """Return docs/approvals.json. It must be there."""
    path = root / "docs" / "approvals.json"
    assert path.is_file(), "an approval writes docs/approvals.json"
    return read_text(path)


def approvals_bytes(root: Path) -> bytes | None:
    """Return the bytes of docs/approvals.json, or None when the file is not there."""
    path = root / "docs" / "approvals.json"
    return path.read_bytes() if path.is_file() else None


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A real git repository with the three documents, committed. Its git has an identity."""
    config = tmp_path / "gitconfig"
    config.write_text(IDENTITY, encoding="utf-8")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    root = tmp_path / "project"
    root.mkdir()
    write_documents(root)
    for arguments in (["init", "-b", "main"], ["add", "-A"], ["commit", "-m", "Documents"]):
        done = run([git_path(), *arguments], root)
        assert done.returncode == 0, done.stderr
    return root


# --- APPR-001: the hash ends an approval ---------------------------------------------------------


def flip_one_character(text: str) -> str:
    """Return the text with one character changed."""
    changed = text.replace("shall lower", "shall lowez", 1)
    assert sum(a != b for a, b in zip(text, changed, strict=True)) == 1
    return changed


def check_design_apart(root: Path) -> None:
    """The design has its own approval, and a change of the spec does not end it."""
    approve(root, "design")
    assert is_approved(root, "design") is True
    design = root / "docs" / "design.md"
    write_text(design, read_text(design) + "\nNote.\n")
    assert is_approved(root, "design") is False
    assert is_approved(root, "spec") is True


def test_appr_001_one_changed_character_ends_the_approval(repo: Path) -> None:
    """EX-025: one character of the approved spec changes, and the spec has no approval."""
    spec = repo / "docs" / "spec.md"
    assert is_approved(repo, "spec") is False
    approve(repo, "spec")
    # The row has the SHA-256 of the document (DEC-006). The design has no approval of its own.
    assert sha256_of(read_text(spec)) in approvals_text(repo)
    assert is_approved(repo, "spec") is True
    assert is_approved(repo, "design") is False
    approved = read_text(spec)
    write_text(spec, flip_one_character(approved))
    assert is_approved(repo, "spec") is False
    # The same text again has the same hash, so the approval is back.
    write_text(spec, approved)
    assert is_approved(repo, "spec") is True
    check_design_apart(repo)


def check_crlf_approval(root: Path, lf_design: str) -> None:
    """An approval of a CRLF text has the hash of the LF text, and the LF text is approved too."""
    design = root / "docs" / "design.md"
    write_text(design, lf_design, newline="\r\n")
    approve(root, "design")
    assert sha256_of(lf_design) in approvals_text(root)
    assert is_approved(root, "design") is True
    write_text(design, lf_design)
    assert is_approved(root, "design") is True
    # A real change still ends the approval, with either line end.
    write_text(design, lf_design + "Note.\n", newline="\r\n")
    assert is_approved(root, "design") is False


def test_appr_001_line_ends_do_not_change_the_hash(repo: Path) -> None:
    """CRLF and LF: an editor or git that changes the line ends does not end an approval."""
    spec = repo / "docs" / "spec.md"
    lf_spec, lf_design = read_text(spec), read_text(repo / "docs" / "design.md")
    assert "\r" not in lf_spec + lf_design
    approve(repo, "spec")
    assert sha256_of(lf_spec) in approvals_text(repo)
    write_text(spec, lf_spec, newline="\r\n")
    assert b"\r\n" in spec.read_bytes()
    assert is_approved(repo, "spec") is True
    check_crlf_approval(repo, lf_design)


# --- the dashboard of a new project, on 127.0.0.1 ------------------------------------------------


def free_port() -> int:
    """Return a TCP port on 127.0.0.1 that nothing listens on now."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port: int = probe.getsockname()[1]
        return port


def request(
    port: int,
    method: str,
    path: str,
    token: str | None = None,
    *,
    sha256: str | None = None,
    spec_sha256: str | None = None,
) -> tuple[int, str]:
    """Send one request to the dashboard and return the status and the text. No retry.

    The token goes in the header `X-Sherpa-Token`, and the hash that the page showed goes in the
    header `X-Sherpa-Hash` (DEC-037, DEC-039: the button sends the hash of the text that its page
    showed). The button of the design also sends the hash of the spec that its page showed, in the
    header `X-Sherpa-Spec-Hash`, because the approval of the design approves the text of the spec.
    """
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
    headers = {} if token is None else {"X-Sherpa-Token": token}
    if sha256 is not None:
        headers["X-Sherpa-Hash"] = sha256
    if spec_sha256 is not None:
        headers["X-Sherpa-Spec-Hash"] = spec_sha256
    try:
        connection.request(method, path, headers=headers)
        answer = connection.getresponse()
        return answer.status, answer.read().decode("utf-8")
    finally:
        connection.close()


def wait_for_server(port: int) -> None:
    """Wait until the dashboard answers (at most 60 s)."""
    deadline = time.monotonic() + 60
    while True:
        try:
            request(port, "GET", "/health")
        except OSError:
            if time.monotonic() > deadline:
                raise
            time.sleep(0.2)
        else:
            return


def new_project(sandbox: Sandbox, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Make a new project with the three documents, committed, and give its folder.

    The hook of the commit is a part of CHK-005. These tests keep git away from it.
    """
    result = sandbox.init("--no-github")
    assert result.returncode == 0, result.stderr
    sandbox.git("config", "core.hooksPath", ".git/hooks")
    for name in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM"):
        monkeypatch.setenv(name, sandbox.env[name])
    write_documents(sandbox.folder)
    sandbox.git("add", "-A")
    sandbox.git("commit", "--no-verify", "-m", "Spec, design and plan")
    return sandbox.folder


@pytest.fixture
def served(sandbox: Sandbox, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[Sandbox, int]]:
    """A new project with its dashboard served on a free port; the port."""
    new_project(sandbox, monkeypatch)
    port = free_port()
    command = [sys.executable, "scripts/dashboard.py", "--port", str(port), "--no-browser"]
    server = subprocess.Popen(command, cwd=sandbox.folder, env=sandbox.env)
    try:
        wait_for_server(port)
        yield sandbox, port
    finally:
        server.terminate()
        server.wait(timeout=20)


def view_of(page: str, key: str) -> str:
    """Return the HTML of one page of the dashboard: from its data-view to the next one."""
    start = page.index(f"data-view='{key}'")
    end = page.find("data-view='", start + 1)
    return page[start : end if end > 0 else len(page)]


def visible(page: str) -> str:
    """Return the visible text of a page, on one line."""
    text = re.sub(r"<style>.*?</style>|<script.*?</script>|<[^>]+>", " ", page, flags=re.DOTALL)
    return " ".join(html.unescape(text).split())


def button(view: str, document: str) -> bool:
    """Say if the view has the approval button of the document (DEC-037)."""
    return re.search(rf"""data-approve=['"]{document}['"]""", view) is not None


def token_of(page: str) -> str:
    """Return the token that the page of the server holds."""
    found = TOKEN.search(page)
    assert found is not None, "each page holds <meta name='sherpa-token' content='...'>"
    return str(found[1])


def shown_hash(view: str, document: str) -> str:
    """Return the hash that the button of the document carries as `data-hash='<64 digits>'`."""
    tag = re.search(rf"""<[^>]*data-approve=['"]{document}['"][^>]*>""", view)
    assert tag is not None, f"the view has no button for the {document}"
    found = re.search(r"""data-hash=['"]([0-9a-f]{64})['"]""", tag[0])
    assert found is not None, "the button carries the hash of the text that its page shows"
    return found[1]


def shown_spec_hash(view: str) -> str:
    """Return the hash of the spec that the button of the design carries as `data-spec-hash`."""
    tag = re.search(r"""<[^>]*data-approve=['"]design['"][^>]*>""", view)
    assert tag is not None, "the view has no button for the design"
    found = re.search(r"""data-spec-hash=['"]([0-9a-f]{64})['"]""", tag[0])
    assert found is not None, "the button of the design carries the hash of the spec that it shows"
    return found[1]


def press(port: int, page: str, document: str) -> int:
    """Do what the button does: POST with the token of the page and the hashes that it shows."""
    view = view_of(page, f"{document}-review")
    sha256 = shown_hash(view, document)
    spec_sha256 = shown_spec_hash(view) if document == "design" else None
    token = token_of(page)
    return request(
        port, "POST", f"/approve/{document}", token, sha256=sha256, spec_sha256=spec_sha256
    )[0]


def head_of(project: Sandbox) -> str:
    """Return the commit that HEAD points to in the project."""
    return project.git("rev-parse", "HEAD")


# --- APPR-002: the approval of the design approves the change of the spec ------------------------


def answer_the_question(root: Path) -> str:
    """Do what an answer of the question gate does, and return the change of the spec."""
    spec, design = root / "docs" / "spec.md", root / "docs" / "design.md"
    before = read_text(spec)
    assert SPEC_LINE in before
    write_text(spec, before.replace(SPEC_LINE, ANSWER, 1))
    write_text(design, read_text(design) + "\nThe refusal gives its reason.\n")
    assert is_approved(root, "spec") is False
    return change_since_approval(root, "spec")


def check_approved_together(project: Sandbox, head: str) -> None:
    """Both documents are approved, and a new commit holds the approval with the documents."""
    root = project.folder
    assert is_approved(root, "design") is True
    assert is_approved(root, "spec") is True
    assert change_since_approval(root, "spec") == ""
    assert head_of(project) != head
    assert project.git("status", "--porcelain", "--", "docs") == ""
    files = project.git("show", "--name-only", "--format=", "HEAD").splitlines()
    assert "docs/approvals.json" in files
    assert "docs/design.md" in files


def test_appr_002_design_approval_also_approves_the_spec_change(
    served: tuple[Sandbox, int],
) -> None:
    """EX-026: an answer of the question gate changed the spec, and one button approves both."""
    project, port = served
    approve(project.folder, "spec")
    assert is_approved(project.folder, "spec") is True
    assert change_since_approval(project.folder, "spec") == ""
    assert "show the reason" in answer_the_question(project.folder)
    page = request(port, "GET", "/")[1]
    view = view_of(page, "design-review")
    assert button(view, "design")
    # The page of the design shows the change of the spec since its approval.
    assert "show the reason" in visible(view)
    head = head_of(project)
    assert press(port, page, "design") < 400
    check_approved_together(project, head)


def check_stale_spec_refused(project: Sandbox, port: int, page: str) -> None:
    """The button of an old page for the design gets 409, with the old hash or with none."""
    view = view_of(page, "design-review")
    design_hash, old_spec_hash = shown_hash(view, "design"), shown_spec_hash(view)
    assert old_spec_hash == sha256_of(read_text(project.folder / "docs" / "spec.md"))
    spec = project.folder / "docs" / "spec.md"
    write_text(spec, read_text(spec).replace(SPEC_LINE, ANSWER, 1))
    assert spec_problems(project.folder) == []
    assert consistency_problems(project.folder) == []
    token, path = token_of(page), "/approve/design"
    stale = request(port, "POST", path, token, sha256=design_hash, spec_sha256=old_spec_hash)
    assert stale[0] == 409
    # The design text is as the page showed it, so only the spec hash is wrong or missing.
    assert request(port, "POST", path, token, sha256=design_hash)[0] == 409


def test_appr_002_spec_edited_after_the_page_cannot_be_approved_by_the_design_button(
    served: tuple[Sandbox, int],
) -> None:
    """APPR-002: the design approval approves the spec text, so its button holds the spec hash."""
    project, port = served
    root = project.folder
    # The spec has an earlier approval (DEC-042), so the page of the design offers its button.
    approve(root, "spec")
    head, rows = head_of(project), approvals_bytes(root)
    page = request(port, "GET", "/")[1]
    check_stale_spec_refused(project, port, page)
    assert is_approved(root, "design") is False
    assert approvals_bytes(root) == rows
    assert head_of(project) == head
    check_fresh_design_page_approves_both(project, port)


def check_fresh_design_page_approves_both(project: Sandbox, port: int) -> None:
    """A page made after the edit shows the new spec hash, and its button approves both texts."""
    root = project.folder
    fresh = request(port, "GET", "/")[1]
    new_spec_hash = shown_spec_hash(view_of(fresh, "design-review"))
    assert new_spec_hash == sha256_of(read_text(root / "docs" / "spec.md"))
    assert press(port, fresh, "design") < 400
    assert is_approved(root, "design") is True
    assert is_approved(root, "spec") is True
    assert new_spec_hash in approvals_text(root)


def check_never_approved_spec_refused(project: Sandbox, port: int, page: str) -> None:
    """The page of the design has no button, and a POST that is right in all else gets 409."""
    root = project.folder
    head = head_of(project)
    assert not button(view_of(page, "design-review"), "design")
    # The documents have no problem, and the hashes are those of the text on the disk, so the
    # only fault of the request is that the spec has no approval (DEC-042).
    assert spec_problems(root) == []
    assert consistency_problems(root) == []
    design_hash = sha256_of(read_text(root / "docs" / "design.md"))
    spec_hash = sha256_of(read_text(root / "docs" / "spec.md"))
    token = token_of(page)
    status, _ = request(
        port, "POST", "/approve/design", token, sha256=design_hash, spec_sha256=spec_hash
    )
    assert status == 409
    check_nothing_approved(project, head)
    assert is_approved(root, "design") is False


def test_appr_002_never_approved_spec_gives_no_design_button_and_a_409(
    served: tuple[Sandbox, int],
) -> None:
    """DEC-042: the design button does not approve a spec that has no earlier approval."""
    project, port = served
    root = project.folder
    page = request(port, "GET", "/")[1]
    # The page of the spec has its button, and the page of the design has none.
    assert button(view_of(page, "spec-review"), "spec")
    check_never_approved_spec_refused(project, port, page)
    # After the approval of the spec, the same page of the design offers its button.
    assert press(port, page, "spec") < 400
    assert is_approved(root, "spec") is True
    fresh = request(port, "GET", "/")[1]
    assert button(view_of(fresh, "design-review"), "design")
    assert press(port, fresh, "design") < 400
    assert is_approved(root, "design") is True
    assert is_approved(root, "spec") is True


def test_appr_002_never_approved_spec_stays_refused_when_it_changes(
    served: tuple[Sandbox, int],
) -> None:
    """DEC-042: an edit of a spec that was never approved gives it no row, and no design button."""
    project, port = served
    root = project.folder
    spec = root / "docs" / "spec.md"
    write_text(spec, read_text(spec).replace(SPEC_LINE, ANSWER, 1))
    assert spec_problems(root) == []
    assert consistency_problems(root) == []
    page = request(port, "GET", "/")[1]
    check_never_approved_spec_refused(project, port, page)


ZERO_HASH = "0" * 64
BAD_SPEC_ROWS = {
    "empty-row": {},
    "no-text": {"sha256": ZERO_HASH},
    "no-sha256": {"text": "A spec text.\n"},
    "short-sha256": {"sha256": "abc123", "text": "A spec text.\n"},
    "non-hex-sha256": {"sha256": "z" * 64, "text": "A spec text.\n"},
    "number-text": {"sha256": ZERO_HASH, "text": 5},
    "null-text": {"sha256": ZERO_HASH, "text": None},
    "number-sha256": {"sha256": 5, "text": "A spec text.\n"},
    "string-row": "approved",
    "list-row": [ZERO_HASH],
}


def check_design_post_refused(project: Sandbox, port: int, page: str) -> None:
    """A POST of the design that is right in all else gets 409 and writes nothing."""
    root = project.folder
    head, rows = head_of(project), approvals_bytes(root)
    design_hash = sha256_of(read_text(root / "docs" / "design.md"))
    spec_hash = sha256_of(read_text(root / "docs" / "spec.md"))
    status, _ = request(
        port, "POST", "/approve/design", token_of(page), sha256=design_hash, spec_sha256=spec_hash
    )
    assert status == 409
    assert approvals_bytes(root) == rows
    assert is_approved(root, "design") is False
    assert head_of(project) == head


@pytest.mark.parametrize("row", BAD_SPEC_ROWS.values(), ids=BAD_SPEC_ROWS.keys())
def test_appr_002_spec_row_with_no_hash_or_no_text_is_no_earlier_approval(
    served: tuple[Sandbox, int], row: object
) -> None:
    """DEC-042: a row of the spec needs a 64-digit `sha256` and a `text` string to count.

    A row that lacks them is no earlier approval, so the page of the design shows no `Approve`
    and no change of the spec, and a POST that is right in all else gets 409 and writes nothing.
    """
    project, port = served
    root = project.folder
    (root / "docs" / "approvals.json").write_bytes(json.dumps({"spec": row}).encode("utf-8"))
    assert spec_problems(root) == []
    assert consistency_problems(root) == []
    page = request(port, "GET", "/")[1]
    assert not button(view_of(page, "design-review"), "design")
    check_design_post_refused(project, port, page)
    # The spec still has its own button; after a real approval of the spec, the design page
    # offers its button.
    assert button(view_of(page, "spec-review"), "spec")
    assert press(port, page, "spec") < 400
    assert is_approved(root, "spec") is True
    assert button(view_of(request(port, "GET", "/")[1], "design-review"), "design")


# --- APPR-003: a POST needs the token of the page ------------------------------------------------


def check_refused(port: int, token: str) -> None:
    """A POST with no token, with an empty token and with a wrong token gets 403."""
    for document in ("spec", "design"):
        assert request(port, "POST", f"/approve/{document}")[0] == 403
        assert request(port, "POST", f"/approve/{document}", "")[0] == 403
        assert request(port, "POST", f"/approve/{document}", "wrong" + token)[0] == 403


def test_appr_003_post_with_no_token_gets_403(served: tuple[Sandbox, int]) -> None:
    """EX-027: a POST with no token gets 403, and the document has no approval."""
    project, port = served
    root = project.folder
    head = head_of(project)
    page = request(port, "GET", "/")[1]
    check_refused(port, token_of(page))
    assert is_approved(root, "spec") is False
    assert is_approved(root, "design") is False
    assert not (root / "docs" / "approvals.json").exists()
    assert head_of(project) == head
    # With the token of the page, the same request is an approval.
    assert press(port, page, "spec") < 400
    assert is_approved(root, "spec") is True
    assert is_approved(root, "design") is False


def test_appr_003_page_opened_before_an_edit_cannot_approve_the_new_text(
    served: tuple[Sandbox, int],
) -> None:
    """DEC-037: the button approves the text that its page showed, not the text on the disk."""
    project, port = served
    root = project.folder
    spec = root / "docs" / "spec.md"
    head = head_of(project)
    page = request(port, "GET", "/")[1]
    old_hash = shown_hash(view_of(page, "spec-review"), "spec")
    assert old_hash == sha256_of(read_text(spec))
    # The spec changes after the page was made; the new text has no problem.
    write_text(spec, read_text(spec).replace(SPEC_LINE, ANSWER, 1))
    assert spec_problems(root) == []
    status, _ = request(port, "POST", "/approve/spec", token_of(page), sha256=old_hash)
    assert status == 409
    check_nothing_approved(project, head)
    check_fresh_page_approves(project, port, old_hash)


def check_nothing_approved(project: Sandbox, head: str) -> None:
    """No approval, no approvals file, and no new commit."""
    assert is_approved(project.folder, "spec") is False
    assert not (project.folder / "docs" / "approvals.json").exists()
    assert head_of(project) == head


def check_fresh_page_approves(project: Sandbox, port: int, old_hash: str) -> None:
    """A page made after the edit shows the new hash, and its button approves the new text."""
    root = project.folder
    fresh = request(port, "GET", "/")[1]
    new_hash = shown_hash(view_of(fresh, "spec-review"), "spec")
    assert new_hash == sha256_of(read_text(root / "docs" / "spec.md"))
    assert new_hash != old_hash
    assert press(port, fresh, "spec") < 400
    assert is_approved(root, "spec") is True
    assert new_hash in approvals_text(root)


def approve_with_hashes(
    root: Path, document: str, *, sha256: str | None = None, spec_sha256: str | None = None
) -> None:
    """Call `approve` with the shown hashes (DEC-043).

    The check of the signature comes first, so that the missing behavior is an AssertionError and
    not a TypeError.
    """
    parameters = inspect.signature(approve).parameters
    assert "sha256" in parameters, "DEC-043: approve takes the keyword `sha256`"
    assert "spec_sha256" in parameters, "DEC-043: approve takes the keyword `spec_sha256`"
    approve(root, document, sha256=sha256, spec_sha256=spec_sha256)


def head_in(repo: Path) -> str:
    """The commit that HEAD names in the repository."""
    return run([git_path(), "rev-parse", "HEAD"], repo).stdout


def test_appr_003_text_changed_after_the_hash_check_is_refused_by_approve(repo: Path) -> None:
    """DEC-043: `approve` compares the shown hashes with the text that it reads before it writes.

    The server checks the shown hash, and the text can change before the write. `approve` takes the
    hashes that the page showed (`sha256`, and `spec_sha256` for the design), and a text that
    differs gives `documents.StaleTextError` (M27: any words, a ValueError), which the server
    answers with 409. Nothing is written or committed.
    """
    spec = repo / "docs" / "spec.md"
    shown_spec = sha256_of(read_text(spec))
    head = head_in(repo)
    write_text(spec, read_text(spec).replace(SPEC_LINE, ANSWER, 1))
    with pytest.raises(documents.StaleTextError):
        approve_with_hashes(repo, "spec", sha256=shown_spec)
    assert not (repo / "docs" / "approvals.json").exists()
    assert head_in(repo) == head


def test_appr_003_old_spec_hash_refuses_the_design_and_the_disk_hashes_approve(repo: Path) -> None:
    """DEC-043: the design hash is right, the spec hash is old, and the design is refused."""
    spec, design = repo / "docs" / "spec.md", repo / "docs" / "design.md"
    shown_spec = sha256_of(read_text(spec))
    shown_design = sha256_of(read_text(design))
    write_text(spec, read_text(spec).replace(SPEC_LINE, ANSWER, 1))
    approve(repo, "spec")
    rows, head = approvals_bytes(repo), head_in(repo)
    with pytest.raises(documents.StaleTextError):
        approve_with_hashes(repo, "design", sha256=shown_design, spec_sha256=shown_spec)
    assert approvals_bytes(repo) == rows
    assert is_approved(repo, "design") is False
    assert head_in(repo) == head
    # With the hashes of the text on the disk, the same call approves.
    approve_with_hashes(
        repo,
        "design",
        sha256=sha256_of(read_text(design)),
        spec_sha256=sha256_of(read_text(spec)),
    )
    assert is_approved(repo, "design") is True


def test_appr_003_text_changed_after_the_hash_check_leaves_the_design_unapproved(
    repo: Path,
) -> None:
    """A design text that differs from the shown hash gives ValueError, and no approval."""
    design = repo / "docs" / "design.md"
    approve(repo, "spec")
    rows, head = approvals_bytes(repo), head_in(repo)
    shown_design = sha256_of(read_text(design))
    write_text(design, read_text(design) + "\nNote.\n")
    spec_hash = sha256_of(read_text(repo / "docs" / "spec.md"))
    with pytest.raises(documents.StaleTextError):
        approve_with_hashes(repo, "design", sha256=shown_design, spec_sha256=spec_hash)
    assert approvals_bytes(repo) == rows
    assert is_approved(repo, "design") is False
    assert run([git_path(), "rev-parse", "HEAD"], repo).stdout == head


# --- M27: a text that changed after the check (APPR-001) -----------------------------------------

# The dashboard of a new project runs inside this wrapper, which changes one thing of it and then
# runs `scripts/dashboard.py` as `__main__`, from the folder of the project. Mode `stale` and mode
# `value` replace `documents.approve` with a call that raises StaleTextError or a plain ValueError
# (the text of a document that changes after the check of its hash, which no test can time).
# Mode `change` changes docs/spec.md and docs/design.md on disk right after the first read of each
# one, when the file `WRAP_ARM` exists: the page reads the first text, and the disk holds the next.
WRAPPER = """\
import builtins, io, json, os, runpy, sys

mode, port = os.environ["WRAP_MODE"], sys.argv[1]
script = os.path.join(os.getcwd(), "scripts", "dashboard.py")
sys.path.insert(0, os.path.dirname(script))
sys.argv = [script, "--port", port, "--no-browser"]
if mode in ("stale", "value"):
    from sherpa import documents

    error = documents.StaleTextError if mode == "stale" else ValueError

    def approve(*args, **kwargs):
        raise error("any words")

    documents.approve = approve
if mode == "change":
    real_open, done = io.open, set()
    edits = json.loads(os.environ["WRAP_EDITS"])

    def patched(file, mode="r", *args, **kwargs):
        name = os.fspath(file).replace("\\\\", "/") if isinstance(file, (str, os.PathLike)) else ""
        key = next((k for k in edits if name.endswith(k)), None)
        if key and key not in done and "r" in mode and "+" not in mode and os.path.exists(
            os.environ["WRAP_ARM"]
        ):
            done.add(key)
            with real_open(file, "rb") as handle:
                raw = handle.read()
            old, new = edits[key]
            text = raw.decode("utf-8")
            changed = text.replace(old, new, 1) if old else text + new
            with real_open(file, "wb") as handle:
                handle.write(changed.encode("utf-8"))
            if "b" in mode:
                return io.BytesIO(raw)
            return io.StringIO(text.replace("\\r\\n", "\\n"))
        return real_open(file, mode, *args, **kwargs)

    io.open = builtins.open = patched
runpy.run_path(script, run_name="__main__")
"""
SPEC_ADDED = "and show the reason"
DESIGN_ADDED = "The refusal gives its reason."


@contextlib.contextmanager
def wrapped_server(sandbox: Sandbox, mode: str, **extra: str) -> Iterator[int]:
    """Serve the dashboard of the project in the wrapper, in the given mode; give the port."""
    wrapper = sandbox.folder.parent / "wrapped_dashboard.py"
    wrapper.write_text(WRAPPER, encoding="utf-8")
    port = free_port()
    env = {**sandbox.env, "WRAP_MODE": mode, **extra}
    server = subprocess.Popen(
        [sys.executable, str(wrapper), str(port)], cwd=sandbox.folder, env=env
    )
    try:
        wait_for_server(port)
        yield port
    finally:
        server.terminate()
        server.wait(timeout=20)


def check_stale_post(project: Sandbox, mode: str, expected: int) -> None:
    """A POST with the token and the shown hash, and an `approve` that raises: the status."""
    root = project.folder
    head, rows = head_of(project), approvals_bytes(root)
    with wrapped_server(project, mode) as port:
        page = request(port, "GET", "/")[1]
        sha256 = shown_hash(view_of(page, "spec-review"), "spec")
        assert sha256 == sha256_of(read_text(root / "docs" / "spec.md"))
        status, _ = request(port, "POST", "/approve/spec", token_of(page), sha256=sha256)
    assert status == expected
    assert approvals_bytes(root) == rows
    assert is_approved(root, "spec") is False
    assert head_of(project) == head


def test_appr_001_text_changed_after_the_check_gets_409_from_the_server(
    sandbox: Sandbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The server answers 409 for the type StaleTextError, and 500 for another ValueError."""
    assert hasattr(documents, "StaleTextError"), "M27: documents.StaleTextError is missing"
    assert issubclass(documents.StaleTextError, ValueError)
    new_project(sandbox, monkeypatch)
    # The words of the error say nothing of a change: the server reads the type, not the words.
    check_stale_post(sandbox, "stale", 409)
    check_stale_post(sandbox, "value", 500)


def hash_matches_shown(view: str, kind: str, texts: tuple[str, str], marker: str) -> None:
    """The hash on the button is the hash of the text that the view shows, never of the disk."""
    first, next_ = texts
    shown = visible(view)
    found = shown_hash(view, kind)
    assert found in {sha256_of(first), sha256_of(next_)}, f"{kind}: the hash is of no known text"
    # The marker is in the view when the page shows the changed text, and then its hash is the
    # one of the changed text. Else the page shows the first text, and the hash is of that.
    changed = marker in shown
    assert found == sha256_of(next_ if changed else first), f"{kind}: hash is not of the shown text"


def page_with_changing_texts(sandbox: Sandbox) -> str:
    """Serve the page while docs/spec.md and docs/design.md change after their first read."""
    arm = sandbox.folder.parent / "armed"
    edits = {
        "docs/spec.md": [SPEC_LINE, ANSWER],
        "docs/design.md": ["", "\n" + DESIGN_ADDED + "\n"],
    }
    extra = {"WRAP_ARM": str(arm), "WRAP_EDITS": json.dumps(edits)}
    with wrapped_server(sandbox, "change", **extra) as port:
        arm.write_text("go", encoding="utf-8")
        return request(port, "GET", "/")[1]


def test_appr_001_button_hashes_are_the_hashes_of_the_shown_text(
    sandbox: Sandbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The spec and the design change after the page reads them and before it makes the buttons."""
    root = new_project(sandbox, monkeypatch)
    spec, design = root / "docs" / "spec.md", root / "docs" / "design.md"
    approve(root, "spec")  # the design has its button only after an earlier approval (DEC-042)
    first_spec, first_design = read_text(spec), read_text(design)
    assert SPEC_ADDED not in first_spec
    assert DESIGN_ADDED not in first_design
    page = page_with_changing_texts(sandbox)
    next_spec, next_design = read_text(spec), read_text(design)
    assert next_spec != first_spec, "the page did not read docs/spec.md"
    assert next_design != first_design, "the page did not read docs/design.md"
    spec_view, design_view = view_of(page, "spec-review"), view_of(page, "design-review")
    hash_matches_shown(spec_view, "spec", (first_spec, next_spec), SPEC_ADDED)
    hash_matches_shown(design_view, "design", (first_design, next_design), DESIGN_ADDED)
    # The button of the design carries the hash of the same spec text that the spec page shows.
    assert shown_spec_hash(design_view) == shown_hash(spec_view, "spec")


FOREIGN_HOST = "The request has a foreign Host."


def request_with_host(
    port: int, method: str, path: str, *, host: str, headers: dict[str, str] | None = None
) -> tuple[int, str]:
    """Send one request with the given `Host` header (DEC-041); return the status and the text."""
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
    try:
        connection.request(method, path, headers={"Host": host, **(headers or {})})
        answer = connection.getresponse()
        return answer.status, answer.read().decode("utf-8")
    finally:
        connection.close()


def check_foreign_host_refused(port: int, page: str, host: str) -> None:
    """A GET and a POST with the foreign Host get 403 and the text, and the token does not leak."""
    token = token_of(page)
    view = view_of(page, "spec-review")
    sent = {
        "X-Sherpa-Token": token,
        "X-Sherpa-Hash": shown_hash(view, "spec"),
    }
    for path in ("/", "/health"):
        status, body = request_with_host(port, "GET", path, host=host)
        assert status == 403, f"GET {path} with Host {host}"
        assert FOREIGN_HOST in body
        assert token not in body
    # The POST has the token and the hash of the page, so only the Host is wrong.
    for document in ("spec", "design"):
        status, body = request_with_host(
            port, "POST", f"/approve/{document}", host=host, headers=sent
        )
        assert status == 403, f"POST {document} with Host {host}"
        assert FOREIGN_HOST in body
        assert token not in body


@pytest.mark.parametrize("name", ["evil.example", "[::1]"])
def test_appr_003_foreign_host_gets_403_for_get_and_post(
    served: tuple[Sandbox, int], name: str
) -> None:
    """DEC-041: a request with a foreign Host gets 403, changes nothing, and leaks no token."""
    project, port = served
    root = project.folder
    head = head_of(project)
    page = request(port, "GET", "/")[1]
    check_foreign_host_refused(port, page, f"{name}:{port}")
    assert is_approved(root, "spec") is False
    assert is_approved(root, "design") is False
    assert not (root / "docs" / "approvals.json").exists()
    assert head_of(project) == head
    # The server still serves its own page and approves with the right Host.
    assert press(port, page, "spec") < 400
    assert is_approved(root, "spec") is True


def test_appr_003_localhost_host_is_accepted(served: tuple[Sandbox, int]) -> None:
    """DEC-041: `localhost:<port>` and `127.0.0.1:<port>` are the server's own Host."""
    project, port = served
    root = project.folder
    for host in (f"localhost:{port}", f"127.0.0.1:{port}"):
        status, body = request_with_host(port, "GET", "/", host=host)
        assert status == 200, f"GET with Host {host}"
        assert FOREIGN_HOST not in body
        assert token_of(body)
    page = request_with_host(port, "GET", "/", host=f"localhost:{port}")[1]
    view = view_of(page, "spec-review")
    sent = {"X-Sherpa-Token": token_of(page), "X-Sherpa-Hash": shown_hash(view, "spec")}
    status, _ = request_with_host(
        port, "POST", "/approve/spec", host=f"localhost:{port}", headers=sent
    )
    assert status < 400
    assert is_approved(root, "spec") is True


# --- APPR-004: a document with a problem has no button -------------------------------------------


def page_of(project: Sandbox) -> str:
    """Run the dashboard with --out, and return the page."""
    out = project.folder.parent / "page.html"
    command = [sys.executable, "scripts/dashboard.py", "--out", str(out)]
    done = run(command, project.folder, project.env)
    assert done.returncode == 0, done.stderr
    return out.read_text("utf-8")


def shows_each(view: str, problems: list[str]) -> bool:
    """Say if the text of the view holds each problem line."""
    shown = visible(view)
    return all(" ".join(problem.split()) in shown for problem in problems)


def approve_then_edit_spec(root: Path) -> None:
    """Approve an answered spec, then put back the first spec: a row and no approval (DEC-042)."""
    spec = root / "docs" / "spec.md"
    first = read_text(spec)
    write_text(spec, first.replace(SPEC_LINE, ANSWER, 1))
    approve(root, "spec")
    write_text(spec, first)
    assert is_approved(root, "spec") is False
    assert spec_problems(root) == []
    assert consistency_problems(root) == []


def check_open_question(project: Sandbox) -> None:
    """EX-028: the spec has an open question (SPEC-003), so its page has no button."""
    write_text(project.folder / "docs" / "spec.md", spec_of(ONE_QUESTION))
    problems = spec_problems(project.folder)
    assert problems != []
    view = view_of(page_of(project), "spec-review")
    assert not button(view, "spec")
    assert shows_each(view, problems)


def check_unknown_id(project: Sandbox) -> None:
    """The plan names an ID that the spec does not have (PLAN-003): the design has no button."""
    root = project.folder
    write_text(root / "docs" / "spec.md", spec_of())
    plan = PLAN.replace("- **Depends on:** PAY-001", "- **Depends on:** PAY-001, PAY-009")
    write_text(root / "docs" / "plan.md", plan)
    assert spec_problems(root) == []
    problems = consistency_problems(root)
    assert problems != []
    page = page_of(project)
    assert not button(view_of(page, "design-review"), "design")
    assert shows_each(view_of(page, "design-review"), problems)
    assert button(view_of(page, "spec-review"), "spec")


def test_appr_004_document_with_a_problem_has_no_button(
    sandbox: Sandbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A document with no problem has its button. One with a problem shows it and has none."""
    root = new_project(sandbox, monkeypatch)
    assert spec_problems(root) == []
    assert consistency_problems(root) == []
    page = page_of(sandbox)
    assert button(view_of(page, "spec-review"), "spec")
    # The design has no problem, but the spec has no earlier approval, so it has no button.
    assert not button(view_of(page, "design-review"), "design")
    approve_then_edit_spec(root)
    page = page_of(sandbox)
    assert button(view_of(page, "spec-review"), "spec")
    assert button(view_of(page, "design-review"), "design")
    check_open_question(sandbox)
    check_unknown_id(sandbox)


def answer_text(body: str) -> str:
    """Return the text of an answer on one line: each string of a JSON answer, or the HTML text."""
    try:
        parsed = json.loads(body)
    except ValueError:
        return visible(body)
    strings: list[str] = []
    pending = [parsed]
    while pending:
        item = pending.pop()
        if isinstance(item, str):
            strings.append(item)
        elif isinstance(item, dict):
            pending.extend(item.values())
        elif isinstance(item, list):
            pending.extend(item)
    return " ".join(" ".join(strings).split())


def check_refused_with_problems(
    project: Sandbox, port: int, document: str, problems: list[str]
) -> None:
    """A POST with the token of the page for a document with a problem: 409 and no change."""
    root = project.folder
    head, rows = head_of(project), approvals_bytes(root)
    token = token_of(request(port, "GET", "/")[1])
    text = read_text(root / "docs" / f"{document}.md")
    spec_hash = sha256_of(read_text(root / "docs" / "spec.md"))
    status, body = request(
        port, "POST", f"/approve/{document}", token, sha256=sha256_of(text), spec_sha256=spec_hash
    )
    assert status == 409
    shown = answer_text(body)
    assert [p for p in problems if " ".join(p.split()) not in shown] == []
    assert approvals_bytes(root) == rows
    assert is_approved(root, "spec") is False
    assert is_approved(root, "design") is False
    assert head_of(project) == head


def test_appr_004_server_refuses_a_post_for_a_document_with_a_problem(
    served: tuple[Sandbox, int],
) -> None:
    """A request that has the token but no button still gets 409 with the problem lines."""
    project, port = served
    root = project.folder
    # The spec has an earlier approval (DEC-042), so a 409 for the design comes from the problems.
    approve_then_edit_spec(root)
    check_open_question_refused(project, port)
    # The plan names an ID that the spec does not have (PLAN-003): the design is refused.
    write_text(root / "docs" / "spec.md", spec_of())
    plan = PLAN.replace("- **Depends on:** PAY-001", "- **Depends on:** PAY-001, PAY-009")
    write_text(root / "docs" / "plan.md", plan)
    assert spec_problems(root) == []
    inconsistent = consistency_problems(root)
    assert inconsistent != []
    check_refused_with_problems(project, port, "design", inconsistent)


def check_open_question_refused(project: Sandbox, port: int) -> None:
    """EX-028: the spec has an open question (SPEC-003), and the two documents are refused."""
    root = project.folder
    write_text(root / "docs" / "spec.md", spec_of(ONE_QUESTION))
    problems = spec_problems(root)
    assert problems != []
    check_refused_with_problems(project, port, "spec", problems)
    # The approval of the design approves the text of the spec, so the same problem refuses it.
    check_refused_with_problems(project, port, "design", problems)


# --- DEC-038: a commit that git refuses leaves the approvals as they were ------------------------


def add_failing_hook(root: Path) -> None:
    """Make the pre-commit hook of the repository refuse each commit."""
    hook = root / ".git" / "hooks" / "pre-commit"
    hook.parent.mkdir(parents=True, exist_ok=True)
    hook.write_bytes(b"#!/bin/sh\necho 'refused by the test' >&2\nexit 1\n")
    hook.chmod(0o755)


def test_dec_038_commit_refused_by_a_hook_leaves_no_approval(repo: Path) -> None:
    """APPR-001: a failed hook raises RuntimeError, and docs/approvals.json is absent."""
    add_failing_hook(repo)
    head = run([git_path(), "rev-parse", "HEAD"], repo).stdout
    with pytest.raises(RuntimeError):
        approve(repo, "spec")
    assert is_approved(repo, "spec") is False
    assert is_approved(repo, "design") is False
    assert not (repo / "docs" / "approvals.json").exists()
    assert run([git_path(), "rev-parse", "HEAD"], repo).stdout == head


def test_dec_038_commit_refused_by_a_hook_keeps_the_old_approval(repo: Path) -> None:
    """The file keeps its old bytes, and the old approval is the one that stands."""
    approve(repo, "spec")
    old_bytes = (repo / "docs" / "approvals.json").read_bytes()
    spec = repo / "docs" / "spec.md"
    old_spec = read_text(spec)
    write_text(spec, old_spec.replace(SPEC_LINE, ANSWER, 1))
    add_failing_hook(repo)
    with pytest.raises(RuntimeError):
        approve(repo, "design")
    assert (repo / "docs" / "approvals.json").read_bytes() == old_bytes
    assert is_approved(repo, "design") is False
    assert is_approved(repo, "spec") is False
    write_text(spec, old_spec)
    assert is_approved(repo, "spec") is True


def test_dec_038_folder_with_no_repository_raises_and_leaves_no_approval(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With no repository, git cannot commit: RuntimeError, and no approvals file."""
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    root = tmp_path / "plain"
    root.mkdir()
    write_documents(root)
    with pytest.raises(RuntimeError):
        approve(root, "spec")
    assert is_approved(root, "spec") is False
    assert not (root / "docs" / "approvals.json").exists()


# --- DEC-038: a file that is bad gives no approval -----------------------------------------------


def approve_both(root: Path) -> str:
    """Approve the two documents and return the text of the approvals file."""
    approve(root, "spec")
    approve(root, "design")
    return approvals_text(root)


@pytest.mark.parametrize(
    "content",
    ["", "not json {", '{"spec": ', "[]", "[1, 2]", '"spec"', "42", "null", "true"],
    ids=["empty", "no-json", "cut", "list", "list-of-numbers", "string", "number", "null", "bool"],
)
def test_dec_038_bad_or_non_dict_approvals_file_gives_no_approval(repo: Path, content: str) -> None:
    """APPR-001: a file that is bad or is not one JSON object gives no approval and no change."""
    approve_both(repo)
    assert is_approved(repo, "spec") is True
    write_text(repo / "docs" / "approvals.json", content)
    assert is_approved(repo, "spec") is False
    assert is_approved(repo, "design") is False
    assert change_since_approval(repo, "spec") == ""
    assert change_since_approval(repo, "design") == ""


def test_dec_038_document_never_approved_has_no_change_since_approval(repo: Path) -> None:
    """With no approvals file, and with a file that holds another document: the answer is ''."""
    design = repo / "docs" / "design.md"
    assert not (repo / "docs" / "approvals.json").exists()
    assert change_since_approval(repo, "spec") == ""
    assert change_since_approval(repo, "design") == ""
    # Approving the spec leaves the design never approved, whatever its text is.
    approve(repo, "spec")
    write_text(design, read_text(design) + "\nNote.\n")
    assert is_approved(repo, "design") is False
    assert change_since_approval(repo, "design") == ""
    # The approved spec has a change only when its text differs from the approved text.
    assert change_since_approval(repo, "spec") == ""


def test_dec_038_approved_document_shows_a_note_in_place_of_the_button(
    sandbox: Sandbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A document with no problem and an approved hash has no button, and a note on its page."""
    root = new_project(sandbox, monkeypatch)
    # The design has a button only when the spec has an earlier approval (DEC-042).
    approve_then_edit_spec(root)
    before = page_of(sandbox)
    spec_before = visible(view_of(before, "spec-review"))
    design_before = visible(view_of(before, "design-review"))
    assert button(view_of(before, "spec-review"), "spec")
    assert button(view_of(before, "design-review"), "design")
    approve(root, "design")
    after = page_of(sandbox)
    for key, document, text_before in (
        ("spec-review", "spec", spec_before),
        ("design-review", "design", design_before),
    ):
        view = view_of(after, key)
        assert not button(view, document)
        assert "approved" in visible(view).lower()
        assert visible(view) != text_before
