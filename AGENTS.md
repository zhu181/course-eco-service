# course-eco-service

## Agent skills

### Issue tracker

Issues live as markdown files under `.scratch/<feature>/`. See `docs/agents/issue-tracker.md`.

### Triage labels

Default five-role vocabulary: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `GLOSSARY.md` at the repo root plus `docs/adr/`. See `docs/agents/domain.md`.

### Checks

Before and after a change, run `python scripts/check_all.py` (manifest, frozen main case, package against the research side, convention registry). Steps: `docs/reproduce.md`.

### Review standards

Judgement calls that no script can settle: `CODING_STANDARDS.md`.

### Truth conventions

Before taking a truth value, answer the five questions in `docs/data-sources.md`; the convention ids live in `data/reference/resolution_sources.json`.
