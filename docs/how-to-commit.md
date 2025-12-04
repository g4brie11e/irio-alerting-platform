# How to commit

## Project structure
- `alerting-platform/*` - code of alerting platform (TODO)
- `test/*` - code of system under test (TODO)
- `docs/*` - official project documentation (along with an up-to-date design doc)
- `archive/*` - loosely connected research, meeting notes, and ideas (flat directory layout, no need for many subdirectories - aim for quick lookup)

All images should be placed in the `img/*` subdirectory of their respective directory.

As the project progresses, some decisions and ideas are no longer relevant in the design doc. To preserve the iterative process of the project, they should be migrated to the `archive/*` directory.

## Commits
- Commit messages should contain **concise** information about commited changes (no need to overdo it, though).
- Branches should be created for **separate** systems/groups of features.
- Code **does not** need to compile after all commits on all branches.
- Code **does** need to compile on the main branch.