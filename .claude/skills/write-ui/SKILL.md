---
name: write-ui
description: >-
  Design the screens of an app with a user interface on the draft spec, before the spec review.
  Writes one plain HTML file for each screen in docs/reference/ui/, the index
  docs/reference/ui/ui.md, and the requirements that the screens add or change in the draft
  spec. Use after /write-spec has a draft with no open question and UI design `yes`, or when
  the user asks to design or change the screens of the next version. Do not use for an app that
  is command-line only, for the code of the user interface, or to approve the spec.
---

# Write UI

Design the screens that the user scenarios of the draft spec need, so that the user reads the spec
and sees its screens in one review. The screens are a part of the spec: the user approves them with
it, once, and the design review shows them with no second approval.

## 1. Check the state

Read `docs/spec.md`. Go on only when all of these are true:

- The spec has no approval yet (the button `Approve` has not been pressed).
- Section 1 (Version) has UI design `yes`. With `no`, the app is command-line only: tell the user
  that it has no UI design step, and stop.
- The table "Open questions" has no row. With a row, the draft is not finished: tell the user to
  go on with `/write-spec`, and stop.

When `docs/reference/ui/ui.md` exists, the screens of an earlier version are there. Change them
for this version, and keep the screens that this version does not touch.

## 2. Read the inputs

- The version block: what is in scope and what is out of scope. A screen shows only what is in
  scope.
- Each user scenario (a `###` heading of section 4, with no ID) and the functional and
  non-functional requirements of its task. A scenario is the source of a screen, and a
  requirement is the source of a field, a control, a message or a state.
- The glossary of section 3. The visible text of a screen uses the Terms, never an Avoid word.
- The UI rules of the project, in `CLAUDE.md` and `docs/design.md`, when the project has them.

## 3. Find the screens

List one screen for each place where a user does a task of a scenario. Give each screen a name of
one to three words, made of Terms, and a file name in kebab-case, such as `late-loans.html`. One
screen can serve several scenarios. Show the list to the user as one item, and ask one question:
whether a screen is missing or too much. Put each other decision to the user by the rules of
`/write-spec` ("Put decisions to the user"): one question in each message, then wait.

## 4. Draw each screen

Write one file for each screen: `docs/reference/ui/<file name>`. Each file is plain HTML that opens
alone in a browser:

- One file, with its styles in one `<style>` element and no script: a screen shows the task, it
  does not do it. No link to another file, a font or an image, local or online: the screen must
  look the same offline and inside the frame of the dashboard.
- Sample data that you invent. Never real user data.
- Each field, control and message that the requirements of its scenarios name, with the Terms of
  the glossary.
- The states that a requirement names, such as the empty list or an error message, each under its
  own heading in the same file.
- The UI rules of the project, such as native controls, one primary action, and hover text on
  each button.

With claude.ai (this session has a tool that publishes a design canvas), you can design the screens
on a canvas with the user first, then write the files from it. Without claude.ai, write the files
directly: the user sees them on the dashboard (step 7).

## 5. Put what the screens need into the spec

A screen often shows a need that the draft does not state: a field, a message, a limit, a rule.
Write each one into `docs/spec.md` as a requirement of the draft, by the rules of `/write-spec`
(EARS, the next free ID, Status `Proposed`), and give it an acceptance example in section 7:
`python scripts/spec_coverage.py --spec` refuses a functional requirement with no example. Change
a requirement that a screen shows to be wrong the same way. The spec stays `Draft`: the user
reviews these requirements with the rest of the spec, so do not review them one by one in the
chat. Ask only a real decision, such as two ways to do a task. A wish that is not in the scope of
this version goes to Out of scope, or to `docs/unapproved-ideas.md`.

## 6. Write the index, last

Write `docs/reference/ui/ui.md` after the last screen. The dashboard counts the UI design as done
when this file exists.

```markdown
# UI screens

Version: <the Name of section 1>. Written with /write-ui on <YYYY-MM-DD>.
Canvas: <the link of the canvas, or "none">.

| Screen | File | Scenarios | What the user does there |
| --- | --- | --- | --- |
| <name> | `<file name>` | <the headings of the scenarios> | <one sentence> |
```

## 7. Finish

1. Commit `docs/reference/ui/` and `docs/spec.md` with the message `UI design of <version name>`.
2. Run `python scripts/dashboard.py --background`. It starts the dashboard, or finds the one that
   runs, and prints its link.
3. Tell the user, in three lines: the screens and the requirements that the step added or changed;
   the link of the spec review, which is the printed link with `#spec-review` at its end; and the
   next step: read the spec review with its screens, and approve the whole spec once.

Never record an approval yourself: only the button `Approve` does. When the user approves or asks for a change in this
session, start `/write-spec`: it records the approval, or puts the change into the draft. Do not
start the design, the plan or the code.
