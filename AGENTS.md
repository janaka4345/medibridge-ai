## Agent skills

### Issue tracker

Issues and specs live as local markdown files under `.scratch/`. See `docs/agents/issue-tracker.md`.

### Triage labels

Default triage labels (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context layout (`GLOSSARY.md` and `docs/adr/` at the repo root). See `docs/agents/domain.md`.

### Pull requests

- **Always target `main` (`--base main`).** Never open a PR targeting another feature branch.
- If a branch was stacked on a prior feature branch, wait for that branch to merge into `main`, rebase onto the updated `main` (`git rebase --onto main <old-base> <branch>`), and open the PR against `main`.
