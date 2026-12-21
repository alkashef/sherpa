# Releases

One row for each release. `python scripts/release.py [--without ID ...]` adds the row. It refuses
the release when the last run has no proof for the last files: the full checks, the hidden
scenarios, the release checks, the checksum of the package, and a test or a human test that passed
for each requirement. Then it publishes the package that passed, merges the version into `main`,
adds the row, adds the tag `v<version>` and pushes. The version is the date of the release, and the
name is the version of `docs/spec.md`, section 1. Without has the IDs of `--without`: the
requirements that the release has no proof of. One release ends a version.

| Version | Name | Date | Without |
| --- | --- | --- | --- |
