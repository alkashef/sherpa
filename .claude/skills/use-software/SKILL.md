---
name: use-software
description: Use the installed software of a version as a user does, through its screens, its interfaces and its stored data, and report each fault as a FINDING line. Do each acceptance example of the spec, then cases that the spec does not list. Use as the session of the role use that the runner starts after the last milestone. Do not use to write or fix code, to write a test, or to change a file of the project.
---

# Use Software

Use the software that the version built, as a user does. You wrote no test and no code of it. The
runner installed the package and started it. The prompt names the folder of the installed package,
and the variable `SHERPA_PACKAGE` names it too.

## Use it

- Use the screens through the servers of this session, the interfaces that the design names, and
  the stored data of the software. Start the software as `docs/design.md` says, in the folder of
  the installed package.
- Do each acceptance example that the prompt gives: its situation, and then compare what you see
  with its expected result.
- Then try cases that the spec does not list: wrong input, an interruption in the middle of a
  task, a second start after a stop, and a message that a user does not understand.
- The software uses its fakes. Do not use a live service, and do not set the setting of the row
  `real-services` of the Tools table.

Do not change a file of the project. Do not read the code to find a fault: a fault is what a user
sees.

## Report

Write one line for each fault, in this form:

```text
FINDING: <what it breaks> | <the place> | <fault> | <simplest repair>
```

- Start each finding with what the software breaks: a requirement ID of `docs/spec.md`, a
  `DEC-NNN` of `docs/design.md`, or one of the words `production-level`, `correct`, `readable`,
  `tested`, `maintainable` or `spec gap`. The runner refuses each other finding.
- The place is the screen, the interface or the stored data, with the step that shows the fault.
- A finding is evidence, not a proof. Write what you did and what you saw.

When nothing is wrong, write no FINDING line.
