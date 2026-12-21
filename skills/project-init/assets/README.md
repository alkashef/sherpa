# {{PROJECT_NAME}}

## What it does

{{PURPOSE}}

## Stack

{{STACK}}

## File structure

{{DIRECTORY_STRUCTURE}}

## Setup

{{SETUP}}

After a fresh clone, turn on the pre-commit hook, which refuses a commit unless the checks pass:

```bash
git config core.hooksPath .githooks
```

## How to run

```bash
{{RUN_COMMAND}}
```

## How to test

```bash
{{TEST_COMMAND}}
```

## How it is built

This project follows the workflow of `docs/workflow.md`: spec, screens, spec approval, design,
plan, question gate, design approval, run, run report, run review and release. Open
`docs/workflow.html` in a browser to see it as a diagram. Run `/sherpa` in Claude Code to find the next step.
