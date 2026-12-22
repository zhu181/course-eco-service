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

### Frozen files

`paper/presentation.md`, `paper/presentation.pdf`, and `paper/slides/` are frozen (ADR 0006): do not update them; maintain only `paper/draft.md` and paper-side artifacts.

### Manuscript form

`paper/draft.md` is review-first with the case fully absorbed (ADR 0008, partially superseding ADR 0007's skeleton): §2 literature review is the main body and §4 discussion carries review-level content only; §3 is a single self-contained case-study chapter that absorbs the methods, results, case-specific discussion, and case limitations — there is no standalone methods chapter and no appendix. Do not reintroduce code, commands, or repo file paths in the manuscript; reproduction details live in `docs/reproduce.md`.
