"""The version checks after the last milestone: the mutation tests and the reviews (M20).

MUT-002, REV-001, REV-002 and REV-003, by points 31 and 32, DEC-005, DEC-114 and DEC-115.

The mutation tests run first, in a worktree of HEAD. The `unit` tests run one time and write the
LCOV report of the row `coverage`. Such a report lists each line that can run, with the count 0
when no test ran it. A changed line of code of the version is a line with no test in two cases only
(DEC-120): the report lists the line with the count 0, or the report has no record of its file.
Some test tools list a statement of more than one line only on its first line, so a continuation
line of a statement counts as the first line of the statement (DEC-127). Each other
line of a file with a record and with no `DA` record of its own cannot run, so it is not a line
with no test. A run that failed, did not end in time or wrote no LCOV report gives a fault of the
kind `tool`, and no mutant runs (DEC-117). Each changed line with a count of 1 or more gets a mutant
(`mutants.make_mutants`). All the mutants together have the time limit MUTANTS_TIME. A mutant
whose run did not end in that time gets the record `mutant` with the state `not run`, and the run
continues.

Then the reviews start: one fresh session of the role `review` for each milestone of the version,
in a worktree of its last commit, and one more for the diff of the whole version. They run at the
same time, three sessions at most. A review session that does not finish gets one more try. The
prompt of a review gives the lines with no test and the mutants that survived on the lines of its
milestone: for a milestone that stayed, the lines of each of its commits (DEC-118).

A finding counts only when its first part names what the code breaks (`is_valid_finding`). Each
other finding is refused. A finding of a requirement at a mutant that survived, whose fault starts
with `Missing test`, gives a fault of the kind `missing test` with that mutant (FIX-004, DEC-147).

Then, with a package, one session of the role `use` uses the installed software as a user does
(USE-001, point 45, DEC-134). It gets the folder of the installed package (the install of the
runner, when SHERPA_PACKAGE names it) and each acceptance example of the spec, and the software
uses its fakes.
"""

import contextlib
import re
import time
from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from pathlib import Path, PurePosixPath
from typing import Final

import check
import spec_coverage

from sherpa import documents, mutants, new_tests, records, reports, repository, sessions
from sherpa.documents import Milestone, Tool
from sherpa.faults import Fault
from sherpa.mutants import Mutant
from sherpa.package import (
    TOOL_KIND,
    Package,
    installed,
    real_setting,
    runner_folder,
    selected_files,
    tail,
)

MUTANTS_TIME: float = 1800.0  # seconds for all the mutants of a version; read at each call
SESSIONS: Final = 3  # the most sessions at one time (section 2.7 of the design)
TRIES: Final = 2  # a review session that does not finish gets one more try (point 35)
ROLE: Final = "review"
SKILL: Final = "/code-review-sherpa"
FINISHED: Final = "finished"
MAIN: Final = "main"
KILLED: Final = "killed"
SURVIVED: Final = "survived"
NOT_RUN: Final = "not run"
SPEC_GAP: Final = "spec gap"
# The words that can start a finding, after a requirement ID and a DEC-NNN (point 32).
NAMES: Final = ("production-level", "correct", "readable", "tested", "maintainable", SPEC_GAP)
BEHAVIOR: Final = "behavior"  # a finding that names a requirement
# A finding of a requirement at a mutant that survived, whose fault starts with these words
# (FIX-004, DEC-147). fixes.py uses this constant for the kind too.
MISSING_TEST: Final = "missing test"
PLACE_PART: Final = 1  # the part of a finding with its `<file>:<line>` (section 3.4)
FAULT_PART: Final = 2  # the part of a finding with its fault
QUALITY: Final = "quality"  # a finding that names a decision or a part of high quality
DECISIONS: Final = "Decisions"
MUTATION: Final = "mutation tests"  # the source of a fault of the run of the tests at HEAD
BLAME_LINE: Final = re.compile(r"^([0-9a-f]{40,64}) (\d+) (\d+)(?: \d+)?$")
BOUNDARY: Final = "boundary"  # git blame: the commit is outside the range
OPENERS: Final = "([{"  # the brackets that keep a statement open on the next line (DEC-122)
CLOSERS: Final = ")]}"
QUOTES: Final = ('"""', "'''", '"', "'")  # the quotes of a string, the longest first (DEC-122)
LINE_COMMENTS: Final = ("//", "--")  # a line that starts with one of them is a comment (DEC-122)
USE_ROLE: Final = "use"  # the session that uses the installed software (USE-001, DEC-134)
USE_SKILL: Final = "/use-software"

Place = tuple[str, int]  # the commit that wrote a line, and the number of the line in that commit


@dataclass(frozen=True)
class Changed:
    """The lines of HEAD that the version changed, and what the mutation tests found on them.

    `lines` gives, for each file and each changed line of HEAD, its place in the commit that wrote
    it. `untested` holds the changed lines of code of HEAD that can run and that no test runs: the
    LCOV report lists them with the count 0, or it has no record of their file (DEC-120). A
    continuation line of a statement counts as the first line of the statement (DEC-127). A line
    that cannot run is not in it. `survived` holds the mutants that no test killed. `faults` holds
    the fault of a run of the tests at HEAD that proves nothing (DEC-117). A line of HEAD counts
    from 1.
    """

    lines: dict[str, dict[int, Place]]
    untested: dict[str, list[int]]
    survived: tuple[Mutant, ...]
    faults: tuple[Fault, ...] = ()


@dataclass(frozen=True)
class Review:
    """One review: its milestone (None for the review of the version), its commit and its base.

    `commits` holds each commit of the milestone, the last one too: a milestone that stayed has more
    than one. `lines` gives, for each file, the number in `commit` of each place that one of these
    commits wrote and that is still in `commit` (DEC-118).
    """

    milestone: Milestone | None
    commit: str
    base: str
    commits: tuple[str, ...] = ()
    lines: dict[str, dict[Place, int]] = field(default_factory=dict)


# The commits of the version (DEC-114(2)).


def git_text(root: Path, *args: str) -> str:
    """Return the output of a git command in the root as text."""
    return check.git(root, *args).decode("utf-8", errors="replace")


def version_base(root: Path) -> str:
    """Return the commit where the version leaves `main`, or "" when there is no such commit."""
    if not repository.has_branch(root, MAIN):
        return ""
    done = check.run_git(root, "merge-base", MAIN, "HEAD", codes=(0, 1))
    return done.stdout.decode("ascii").strip()


def empty_tree(root: Path) -> str:
    """Return the ID of the empty tree: the base of a diff that holds each file of a commit."""
    return git_text(root, "hash-object", "-t", "tree", "--stdin").strip()


def parent_of(root: Path, commit: str) -> str:
    """Return the first parent of the commit, or the empty tree for a commit with no parent."""
    done = check.run_git(root, "rev-parse", "--verify", "--quiet", f"{commit}^", codes=(0, 1))
    return done.stdout.decode("ascii").strip() or empty_tree(root)


def span(base: str) -> str:
    """Return the range of commits of the version from its base to HEAD."""
    return f"{base}..HEAD" if base else "HEAD"


def named(number: int, subject: str, module: str) -> Milestone:
    """Return a milestone with its number, the title of its commit and its module."""
    title = subject.removeprefix(f"M{number}:").strip()
    return Milestone(number, title, "", "", (), (), module, (), (), (), (), "")


def milestone_reviews(root: Path, base: str) -> list[Review]:
    """Return one review for each milestone of the version: that of its last commit.

    A milestone is a number of the trailer `Sherpa-Milestone`. A milestone that stayed has more
    than one commit, and only its last commit gets a review (REV-001). The review keeps each commit
    of the milestone, so that it gets the lines of all of them (REV-002, DEC-118).
    """
    record, part = repository.RECORD, repository.PART
    keys = (repository.MILESTONE, repository.MODULE)
    trailers = part.join(f"%(trailers:key={key},valueonly)" for key in keys)
    form = f"{record}%H{part}%s{part}{trailers}"
    last: dict[int, tuple[str, str, str]] = {}
    commits: dict[int, list[str]] = {}
    for entry in git_text(root, "log", "--reverse", f"--format={form}", span(base)).split(record):
        parts = [text.strip() for text in entry.split(part)]
        if len(parts) != len(keys) + 2:
            continue
        number = repository.NUMBER.fullmatch(parts[2])
        if number:
            module = "" if parts[3] == repository.NONE else parts[3]
            last[int(number[1])] = (parts[0], parts[1], module)
            commits.setdefault(int(number[1]), []).append(parts[0])
    return [
        Review(
            named(number, subject, module),
            commit,
            parent_of(root, commit),
            tuple(commits[number]),
        )
        for number, (commit, subject, module) in last.items()
    ]


# The changed lines (DEC-115).


def blamed(root: Path, base: str, name: str, tip: str = "HEAD") -> dict[int, Place]:
    """Return each line of the file in the tip that a commit of the version wrote, with its place.

    A file that the tip does not have gives no line.
    """
    if check.run_git(root, "cat-file", "-e", f"{tip}:{name}", codes=(0, 128)).returncode:
        return {}
    args = ("blame", "--porcelain", "--root", f"{base}..{tip}" if base else tip, "--", name)
    output = git_text(root, *args)
    places: dict[int, Place] = {}
    outside: set[str] = set()
    last = ""
    for text in output.split("\n"):
        found = BLAME_LINE.match(text)
        if found:
            last = found[1]
            places[int(found[3])] = (last, int(found[2]))
        elif text == BOUNDARY:
            outside.add(last)
    return {line: place for line, place in places.items() if place[0] not in outside}


def changed_names(root: Path, base: str) -> list[str]:
    """Return each file of HEAD that the version added or changed, as a path with `/`."""
    if base:
        args = ("diff", "--name-only", "-z", "--no-renames", "--diff-filter=d", base, "HEAD")
        return check.names_of(check.git(root, *args))
    return check.names_of(check.git(root, "ls-tree", "-r", "--name-only", "-z", "HEAD"))


def code_names(table: Mapping[str, Tool], names: Sequence[str]) -> list[str]:
    """Return the files that the row `unit` selects and that are no test file."""
    unit, tests = table.get(mutants.UNIT), table.get(check.TEST_FILES)
    selected = unit.files if unit is not None else ()
    test_files = tests.files if tests is not None else ()
    return [
        name
        for name in names
        if check.matches(name, selected) and not check.matches(name, test_files)
    ]


def changed_lines(root: Path, base: str, table: Mapping[str, Tool]) -> dict[str, dict[int, Place]]:
    """Return the changed lines of HEAD in each file of the code, with their places."""
    names = code_names(table, changed_names(root, base))
    lines = {name: blamed(root, base, name) for name in names}
    return {name: places for name, places in lines.items() if places}


# The mutation tests (MUT-002, DEC-114(1)).


def unit_row(table: Mapping[str, Tool]) -> tuple[Tool, str] | None:
    """Return the row `unit` and the LCOV report of the row `coverage`, or None.

    With no `unit` command with a report and `{files}`, or no LCOV report, no test tells which
    line runs, so no mutant runs. With no Files cell in the row `unit`, `check.py` selects no test
    file for it, so no mutant runs either (DEC-117).
    """
    unit, coverage = table.get(mutants.UNIT), table.get(mutants.COVERAGE)
    if unit is None or not unit.command or not unit.report or check.FILES not in unit.command:
        return None
    if not unit.files:
        return None
    if coverage is None or not coverage.report:
        return None
    return unit, coverage.report


def ran_lines(
    folder: Path, table: Mapping[str, Tool], tests: Sequence[str], lcov: str
) -> dict[str, dict[int, int]] | Fault:
    """Run the tests one time in the folder, and give the lines that the LCOV report lists.

    The result has each file of the code that the report has a record of, with each line of its
    `DA` records and the sum of the counts of the line: 0 when no test ran it (DEC-120). A file of
    the tests, or a file outside the folder, is not in it (`new_tests.code_name`). With no test, it
    is empty. A run that failed, did not end in time or wrote no LCOV report proves nothing: a
    mutant would count as killed, or no line would run. It gives a fault of the kind `tool`
    (DEC-117).
    """
    if not tests:
        return {}
    _, done = mutants.run_tests(folder, tests, check.CHECK_SECONDS, lcov)
    report = folder.joinpath(*PurePosixPath(lcov).parts)
    if done.code or done.timed_out or not report.is_file():
        how = "did not end in time" if done.timed_out else "failed or wrote no LCOV report"
        text = f"The unit tests at HEAD {how}, so no mutant ran.\n{tail(done.output)}"
        return Fault(TOOL_KIND, text.strip(), MUTATION)
    row = table.get(check.TEST_FILES)
    patterns = (*(row.files if row is not None else ()), *tests)
    found: dict[str, dict[int, int]] = {}
    for name, counts in reports.listed_lines(report).items():
        relative = new_tests.code_name(folder, name, patterns)
        if relative is not None:
            lines = found.setdefault(relative, {})
            for line, count in counts.items():
                lines[line] = lines.get(line, 0) + count
    return found


def is_code_line(text: str) -> bool:
    """Tell if a line holds code: a line that is not blank and is no comment."""
    return bool(text.strip()) and not text.lstrip().startswith(mutants.COMMENTS)


def has_no_test(listed: Mapping[str, Mapping[int, int]], name: str, line: int) -> bool:
    """Tell if no test ran a line that can run, by the lines that the LCOV report lists (DEC-120).

    Case 1: the report lists the line with the count 0. Case 2: the report has no record of the
    file. A line of a file with a record and with no `DA` record of its own cannot run.
    """
    counts = listed.get(name)
    return counts is None or counts.get(line) == 0


def _past_string(text: str, place: int, quote: str) -> tuple[int, str]:
    r"""Read the string that is open at a place of a line, up to its end or the end of the line.

    Give the place after what it read, and the quote of the string while it is still open ("" when
    it ended). A sign after a `\` does not end the string.
    """
    while place < len(text):
        if text[place] == "\\":
            place += 2
        elif text.startswith(quote, place):
            return place + len(quote), ""
        else:
            place += 1
    return place, quote


def _opened_string(text: str, place: int) -> str:
    r"""Give the quote of the string that starts at a place of a line out of a string (DEC-127).

    Give "" when no string starts there. A `"` or a `'` with no closing quote on its line (by the
    rule of `_past_string`) starts a string only when the line, with the spaces at its end removed,
    ends with `\`. Else it is a usual character.
    """
    quote = next((sign for sign in QUOTES if text.startswith(sign, place)), "")
    if len(quote) != 1 or not _past_string(text, place + 1, quote)[1]:
        return quote
    return quote if text.rstrip().endswith("\\") else ""


def _scan_line(text: str, depth: int, quote: str) -> tuple[int, str, bool]:
    r"""Read one line of a statement from its state at the start of the line (DEC-127).

    The state is the brackets still open, and the quote of the string still open ("" for none).
    Give the state at the end of the line, and if a `\` at the end of its code joins the next line.
    A bracket, a `#` or a `\` in a string does not count, and a trailing comment after `#` is not
    code. A string between one `"` or one `'` ends with its line, unless a `\` joins the next line.
    A `"` or a `'` with no closing quote on a line that does not end with `\` starts no string: it
    is a usual character, and the brackets, the `#` and the quotes after it count.
    """
    if not quote and text.lstrip().startswith(LINE_COMMENTS):
        return depth, quote, False  # a line that is only a comment
    end, place = len(text), 0
    while place < len(text):
        if quote:
            place, quote = _past_string(text, place, quote)
        elif text[place] == "#":
            end = place  # a trailing comment: the rest of the line is not code
            break
        else:
            quote = _opened_string(text, place)
            depth += (text[place] in OPENERS) - (text[place] in CLOSERS)
            place += len(quote) or 1
    joined = text[:end].rstrip().endswith("\\")
    ends = len(quote) == 1 and not joined  # a string on one line ends with its line
    return depth, "" if ends else quote, joined


def _counted_line(texts: Sequence[str], counts: Mapping[int, int], line: int) -> int:
    """Give the line whose `DA` record counts for a line (DEC-127).

    Some test tools list a statement of more than one line only on its first line. A
    line with no `DA` record of its own is a continuation line of the statement of the listed line
    before it when a bracket of that statement is still open, when a string of that statement
    between three quotes is still open, or when the code of the line before it ends with a
    backslash: it counts as that listed line. Each other line counts as itself.
    """
    start = max((number for number in counts if number < line), default=None)
    if line in counts or start is None:
        return line
    depth, quote, joined = 0, "", True
    for text in texts[start - 1 : line - 1]:
        if depth <= 0 and not quote and not joined:
            return line  # the statement of the listed line ended before this line
        depth, quote, joined = _scan_line(text, depth, quote)
    return start if depth > 0 or quote or joined else line


def untested_lines(
    folder: Path, lines: Mapping[str, Mapping[int, Place]], listed: Mapping[str, Mapping[int, int]]
) -> dict[str, list[int]]:
    """Return the changed lines of code that no test ran, by file (`has_no_test`, DEC-120).

    `listed` holds the lines that the LCOV report lists, by file of the code, with their counts.
    A line of code is not blank and is no comment. A continuation line of a statement counts as
    the first line of the statement (`_counted_line`, DEC-127).
    """
    found: dict[str, list[int]] = {}
    for name, places in lines.items():
        path = mutants.file_of(folder, name)
        texts = [text for text, _ in mutants.split_lines(path.read_bytes())] if path else []
        counts = listed.get(name, {})
        numbers = [
            line
            for line in sorted(places)
            if line <= len(texts) and is_code_line(texts[line - 1])
            if has_no_test(listed, name, _counted_line(texts, counts, line))
        ]
        if numbers:
            found[name] = numbers
    return found


def mutant_state(folder: Path, mutant: Mutant, tests: Sequence[str], end: float) -> str:
    """Run the tests on the mutant until the end time, and give its state.

    The state is `not run` when the time limit of the mutants stopped the run. It is "" for a
    mutant that does not count, such as one that does not compile, or one whose run its own time
    limit (`mutants.TIME_LIMIT`) stopped with no case that kills it (DEC-119).
    """
    left = end - time.monotonic()
    if left <= 0:
        return NOT_RUN
    run = mutants.mutant_results(folder, mutant, tests, min(mutants.TIME_LIMIT, left))
    if run.timed_out and left < mutants.TIME_LIMIT:
        return NOT_RUN  # the time limit of the mutants stopped the command (CMD-001, DEC-117)
    killed = mutants.run_killed(folder, run)
    if killed is None:
        return ""
    return KILLED if killed else SURVIVED


def run_mutants(
    root: Path, folder: Path, lines: Mapping[str, Sequence[int]], tests: Sequence[str]
) -> tuple[Mutant, ...]:
    """Run a mutant of each line, add a record `mutant` for each one, and give those that survived.

    All the mutants together have the time limit MUTANTS_TIME, from the first mutant on.
    """
    end = time.monotonic() + MUTANTS_TIME
    survived: list[Mutant] = []
    for mutant in mutants.make_mutants(folder, lines):
        state = mutant_state(folder, mutant, tests, end)
        if state:
            records.add(root, "mutant", file=mutant.file, line=mutant.line, state=state)
        if state == SURVIVED:
            survived.append(mutant)
    return tuple(survived)


def tested_in(root: Path, folder: Path, lines: dict[str, dict[int, Place]]) -> Changed:
    """Run the tests and the mutants of the changed lines in the worktree of HEAD (the folder)."""
    table = documents.tools(folder)
    row = unit_row(table)
    if row is None:
        return Changed(lines, {}, ())
    tests = selected_files(folder, row[0])
    ran = ran_lines(folder, table, tests, row[1])
    if isinstance(ran, Fault):
        return Changed(lines, {}, (), (ran,))
    mutated = {
        name: sorted(line for line in places if ran.get(name, {}).get(line, 0) >= 1)
        for name, places in lines.items()
    }
    survived = run_mutants(root, folder, mutated, tests) if tests else ()
    return Changed(lines, untested_lines(folder, lines, ran), survived)


def mutation_tests(root: Path, base: str) -> Changed:
    """Run the mutation tests on the changed lines of the version, in a worktree of HEAD."""
    table = documents.tools(root)
    lines = changed_lines(root, base, table)
    if not lines:
        return Changed({}, {}, ())
    head = repository.commit_of(root, "HEAD")
    with repository.worktree(root, head) as folder, new_tests.dependency_links(root, folder, table):
        return tested_in(root, folder, lines)


# The reviews (REV-001, REV-002, DEC-114(2) to (4)).


def milestone_lines(root: Path, base: str, review: Review, names: Sequence[str]) -> Review:
    """Return the review with the number in its commit of each place that its milestone wrote.

    The commits of a milestone that stayed all count, and the lines that an earlier commit wrote
    keep their places in the last commit (DEC-118).
    """
    found: dict[str, dict[Place, int]] = {}
    for name in names:
        places = {
            place: line
            for line, place in blamed(root, base, name, review.commit).items()
            if place[0] in review.commits
        }
        if places:
            found[name] = places
    return replace(review, lines=found)


def shown_line(review: Review, changed: Changed, name: str, line: int) -> int:
    """Return the number of a line of HEAD in the commit of the review, or 0 when it is not there.

    The review of a milestone gets only the lines that a commit of the milestone wrote.
    """
    place = changed.lines.get(name, {}).get(line)
    if place is None:
        return 0
    if review.milestone is None:
        return line
    return review.lines.get(name, {}).get(place, 0)


def _shown_survivors(review: Review, changed: Changed) -> list[tuple[str, Mutant]]:
    """Return each mutant that survived on a line of the review, with its shown `<file>:<line>`.

    The prompt of the review and `survivor_of` use these places, so the two always agree.
    """
    return [
        (f"{mutant.file}:{shown}", mutant)
        for mutant in changed.survived
        if (shown := shown_line(review, changed, mutant.file, mutant.line))
    ]


def review_facts(review: Review, changed: Changed) -> tuple[list[str], list[str]]:
    """Return the lines with no test and the mutants that survived on the lines of the review."""
    untested = [
        f"{name}:{shown}"
        for name, numbers in changed.untested.items()
        for line in numbers
        if (shown := shown_line(review, changed, name, line))
    ]
    survived = [
        f"{place}: {mutant.new.strip()}" for place, mutant in _shown_survivors(review, changed)
    ]
    return untested, survived


def listed(title: str, items: Sequence[str]) -> list[str]:
    """Return a title and one list item for each item, or the title with `none`."""
    return [f"{title}:", *(f"- {item}" for item in items)] if items else [f"{title}: none."]


def review_prompt(review: Review, changed: Changed) -> str:
    """Return the prompt of a review: its diff, its lines with no test and its mutants."""
    if review.milestone is None:
        what = "the whole version. Look for the faults between two milestones"
    else:
        what = f"milestone M{review.milestone.id} ({review.milestone.title})"
    untested, survived = review_facts(review, changed)
    earlier = ", ".join(review.commits[:-1])
    stayed = [f"The milestone stayed before, so its commits {earlier} wrote lines too."]
    return "\n".join(
        [
            f"{SKILL}",
            f"Review the change of {what}.",
            f"The diff is `git diff {review.base} {review.commit}`. The folder holds the commit "
            f"{review.commit}. Do not change a file.",
            *(stayed if earlier else []),
            *listed("The lines with no test (<file>:<line>)", untested),
            *listed("The mutants that survived (<file>:<line>: <the changed line>)", survived),
            "Start each finding with what the code breaks: a requirement ID of docs/spec.md, a "
            "DEC-NNN of docs/design.md, or one of the words production-level, correct, readable, "
            "tested, maintainable or spec gap. The runner refuses each other finding.",
            "When a mutant of the list changes a behavior of the spec, report a missing test: the "
            "requirement ID, then only the <file>:<line> of the mutant as the list gives it, with "
            "no changed line, then a "
            "fault that starts with `Missing test:` and says the behavior that no test examines, "
            "with no text of the code.",
            "FINDING: <what it breaks> | <file:line> | <fault> | <simplest repair>",
        ]
    )


def review_session(root: Path, review: Review, folder: Path, prompt: str) -> list[tuple[str, ...]]:
    """Run the session of a review in its folder, with one more try, and give its findings.

    A session that does not finish two times gives no finding (point 35).
    """
    for _ in range(TRIES):
        report = sessions.run_session(root, ROLE, prompt, review.milestone, folder)
        if report.state == FINISHED:
            return report.lines.get("FINDING", [])
    return []


def finding_kind(root: Path, first: str) -> str:
    """Return the kind of the fault of a valid finding by its first part (DEC-115)."""
    if first.lower() == SPEC_GAP:
        return SPEC_GAP
    return BEHAVIOR if first in requirement_ids(root) else QUALITY


def survivor_of(review: Review, changed: Changed, parts: Sequence[str]) -> Mutant | None:
    """Return the mutant that survived of a finding that reports a missing test, or None.

    The third part of the finding starts with the words `missing test`, in any case, after its
    spaces. The second part, with no space at its ends, is the `<file>:<line>` of a mutant that
    survived, as the prompt of the review shows it (`shown_line`, DEC-147).
    """
    if len(parts) <= FAULT_PART or not parts[FAULT_PART].strip().lower().startswith(MISSING_TEST):
        return None
    place = parts[PLACE_PART].strip()
    found = (mutant for shown, mutant in _shown_survivors(review, changed) if shown == place)
    return next(found, None)


def finding_fault(root: Path, review: Review, parts: Sequence[str], changed: Changed) -> Fault:
    """Return the fault of a valid finding of a review (DEC-115).

    A finding of a requirement at a mutant that survived, whose fault starts with `missing test`,
    gives a `missing test` with that mutant (FIX-004, DEC-147). Each other finding of a requirement
    gives a `behavior`.
    """
    first = parts[0].strip()
    kind = finding_kind(root, first)
    milestone = review.milestone
    label = f"M{milestone.id}" if milestone is not None else "the version"
    text = f"The review of {label}: {' | '.join(parts)}"
    module = milestone.module if milestone is not None else ""
    if kind != BEHAVIOR:
        return Fault(kind, text, ROLE, "", module)
    mutant = survivor_of(review, changed, parts)
    if mutant is None:
        return Fault(BEHAVIOR, text, ROLE, first, module)
    return Fault(MISSING_TEST, text, ROLE, first, module, mutant)


def run_reviews(root: Path, reviews: Sequence[Review], changed: Changed) -> list[Fault]:
    """Run the reviews at the same time, three sessions at most, each in a worktree of its commit.

    Give the fault of each valid finding. Each other finding is refused (REV-003). A finding at a
    mutant that survived can be a missing test with that mutant (DEC-147).
    """
    table = documents.tools(root)
    with contextlib.ExitStack() as stack:
        folders = [stack.enter_context(repository.worktree(root, item.commit)) for item in reviews]
        for folder in folders:  # a reviewer can run a test (DEC-081, DEC-117)
            stack.enter_context(new_tests.dependency_links(root, folder, table))
        with ThreadPoolExecutor(max_workers=SESSIONS) as pool:
            started = [
                pool.submit(review_session, root, item, folder, review_prompt(item, changed))
                for item, folder in zip(reviews, folders, strict=True)
            ]
            found = [future.result() for future in started]
    return [
        finding_fault(root, item, parts, changed)
        for item, findings in zip(reviews, found, strict=True)
        for parts in findings
        if is_valid_finding(root, parts)
    ]


# The findings (REV-003, DEC-114(5)).


def requirement_ids(root: Path) -> set[str]:
    """Return the ID of each requirement row of docs/spec.md, functional or non-functional."""
    lines = spec_coverage.read_lines(documents.path_of(root, "spec"))
    return set(spec_coverage.spec_ids_of(lines))


def decision_ids(root: Path) -> set[str]:
    """Return the ID of each row of the table Decisions of docs/design.md."""
    rows = documents.table(root, "design", DECISIONS)
    return {row.get("ID", "").strip() for row in rows} - {""}


def is_valid_finding(root: Path, parts: Sequence[str]) -> bool:
    """Tell if the first part of a finding names what the code breaks (REV-003, point 32).

    It names a requirement row of docs/spec.md, a row of the table Decisions of docs/design.md, or
    one of the words of NAMES (in any case). An example ID, and an ID that the documents do not
    have, name nothing.
    """
    first = parts[0].strip() if parts else ""
    if first.lower() in NAMES:
        return True
    return bool(first) and (first in requirement_ids(root) or first in decision_ids(root))


# The use of the installed software (USE-001, DEC-134).


def example_lines(root: Path) -> list[str]:
    """Return one line for each acceptance example of the spec that is not withdrawn.

    A line gives the cells of its row: the ID, the requirement IDs, the situation and the expected
    result.
    """
    lines = spec_coverage.read_lines(documents.path_of(root, "spec"))
    return [
        f"- {' | '.join(cells)}"
        for cells in spec_coverage.id_rows(lines)
        if spec_coverage.prefix_of(cells[0]) == spec_coverage.EXAMPLE_PREFIX
        and not spec_coverage.is_withdrawn(cells)
    ]


def use_prompt(root: Path, folder: Path) -> str:
    """Return the prompt of the session that uses the software installed in the folder."""
    return "\n".join(
        [
            USE_SKILL,
            f"Use the installed software of this version as a user does. It is installed in the "
            f"folder {folder}, and the variable SHERPA_PACKAGE names that folder too. Use its "
            "screens, its interfaces and its stored data, through the servers of this session.",
            "Do each acceptance example of docs/spec.md (the ID, the requirement IDs, the "
            "situation and the expected result):",
            *(example_lines(root) or ["- none"]),
            "Then try cases that the spec does not list: wrong input, an interruption in the "
            "middle of a task, and a message that a user does not understand.",
            "The software uses its fakes: use no live service. Change no file of the project.",
            "Start each finding with what the software breaks: a requirement ID of docs/spec.md, a "
            "DEC-NNN of docs/design.md, or one of the words production-level, correct, readable, "
            "tested, maintainable or spec gap. The runner refuses each other finding.",
            "FINDING: <what it breaks> | <the place> | <fault> | <simplest repair>",
        ]
    )


def use_settings(table: Mapping[str, Tool], folder: Path) -> dict[str, str]:
    """Return the variables of the session `use`: the installed folder, and no real service.

    The setting of the row `real-services` gets an empty value, so the software uses its fakes,
    also when the runner has the setting (DEC-111(3)).
    """
    extra = {check.PACKAGE_VARIABLE: str(folder)}
    real = real_setting(dict(table))
    if real is not None:
        extra[real[0]] = ""
    return extra


def use_findings(root: Path, folder: Path, prompt: str) -> list[tuple[str, ...]]:
    """Run the session `use` in a worktree of HEAD, with one more try, and give its findings.

    The worktree holds the `.mcp.json` of the project, so the session gets its servers (DEC-053).
    A session that does not finish two times gives no finding (point 35).
    """
    table = documents.tools(root)
    head = repository.commit_of(root, "HEAD")
    with (
        repository.worktree(root, head) as place,
        new_tests.dependency_links(root, place, table),
        sessions.settings(use_settings(table, folder)),
    ):
        for _ in range(TRIES):
            report = sessions.run_session(root, USE_ROLE, prompt, None, place)
            if report.state == FINISHED:
                return report.lines.get("FINDING", [])
    return []


def use_faults(root: Path, package: Package) -> list[Fault]:
    """Let one session use the installed software, and give the fault of each valid finding.

    When SHERPA_PACKAGE names the folder of the install of the runner, the session uses that
    install, and the package does not install a second time (DEC-134). Each start of the package
    uses the fakes, as the session does (DEC-138). A package that does not install or start, or
    that has no proof, gives one fault of the kind `tool`: the session cannot use it.
    """
    with contextlib.ExitStack() as stack:
        try:
            folder = runner_folder() or stack.enter_context(installed(root, package))
        except (ValueError, RuntimeError) as error:
            text = f"The session {USE_ROLE} cannot use the package: {error}"
            return [Fault(TOOL_KIND, text, USE_ROLE)]
        findings = use_findings(root, folder, use_prompt(root, folder))
    faults = []
    for parts in findings:
        if is_valid_finding(root, parts):
            first = parts[0].strip()
            kind = finding_kind(root, first)
            text = f"The use of the installed software: {' | '.join(parts)}"
            faults.append(Fault(kind, text, USE_ROLE, first if kind == BEHAVIOR else ""))
    return faults


def version_faults(root: Path, package: Package | None) -> list[Fault]:
    """Run the mutation tests, then the reviews, then the use, and give the faults.

    The milestones of the version are the commits of HEAD that `main` does not have and that have
    the trailer `Sherpa-Milestone`. Each one gets a review of its commit, and the version gets one
    review of its whole diff. The checks read the commits, not the package, so `package` can be
    None: a project with no package, or a package that did not build (DEC-115). With a package,
    one session of the role `use` then uses it while it is installed (DEC-134).

    Raises:
        ValueError: If the Tools table cannot be read.
        check.CheckError: If git fails.
    """
    root = Path(root)
    base = version_base(root)
    changed = mutation_tests(root, base)
    head = repository.commit_of(root, "HEAD")
    names = list(changed.lines)
    reviews = [milestone_lines(root, base, item, names) for item in milestone_reviews(root, base)]
    if head != base:
        reviews.append(Review(None, head, base or empty_tree(root)))
    faults = [*changed.faults, *run_reviews(root, reviews, changed)]
    if package is not None:
        faults += use_faults(root, package)
    return faults
