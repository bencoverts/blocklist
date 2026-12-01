# Workflow tests

This data-only repository has no application test framework. These tests use
Python's standard-library `unittest` runner, Bash, and GNU coreutils, available
on the workflows' Ubuntu runners. No Python packages or credentials are needed.

Run from the repository root:

```sh
python3 -m unittest discover -s tests -v
```

The suite extracts the named literal `run: |` blocks from the existing update
and release workflows and executes their actual Bash with GitHub Actions'
`-e -o pipefail` settings. Each test uses a temporary working directory, local
source fixtures, and stubbed `curl`, `git`, and `gh` commands. No downloads,
repository writes, or release API calls are performed outside that directory.

Coverage focuses on the previously untested stored-data and publication paths:

- Aborting before summary/Git changes when any download fails.
- Preserving downloaded bytes, counting nonempty entries, and replacing only
  the README summary.
- Keeping files at exactly 50 MiB intact and reconstructing larger files from
  correctly ordered chunks without losing bytes (for all three list types).
- Replacing an existing release or creating a missing release with all three
  assets and their entry counts; propagating deletion and creation failures.

The size tests create temporary fixtures of roughly 50–150 MiB. Tests do not
exercise WireGuard, real authentication, source availability, remote Git state,
or GitHub's release API. They characterize current behavior rather than prove
that downloaded content is valid or that release replacement is atomic.
