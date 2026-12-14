# Local development and contribution guide

## Setup

Open the repository root in VS Code. Follow the [README](README.md) to install the backend dependencies, configure a local database and start the application. Use a separate local/test database, not the deployed database. In VS Code, install the recommended extensions and use **Python: Select Interpreter** to select the backend virtual environment.

Run **Tasks: Run Task → Frontend: install dependencies** once after cloning or when the dependency lockfile changes.

## Work on a branch

```bash
git switch main
git pull --ff-only origin main
git switch -c fix/short-description
```

Make one focused change, inspect it with `git diff`, and run **Tasks: Run Task → Project: verify** before committing. This workspace task runs the following checks:

- Backend: run tests (pytest from `backend/`).
- Frontend: build (TypeScript and Vite).

These local checks do not replace the complete CI workflow. Review the GitHub Actions results on your pull request.

## Manual verification

Confirm a demo order, verify reserved and available stock, then cancel the order and verify the reservation is released. Use a disposable local database.

Record actual results; do not mark a check as passed unless it was run successfully.

## Commit and review

```bash
git status
git add <changed-file>
git diff --cached
git commit -m "fix: describe the actual change"
git push -u origin HEAD
```

Open a pull request against `main`. Describe the issue, implementation, tests actually performed, and any remaining limitations. Review the diff and check CI before merging. Preserve accurate authorship and contribution history; do not commit secrets, local databases, virtual environments or dependency directories.
