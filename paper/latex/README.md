# LaTeX export (`paper/latex/main.tex`)

`paper/latex/main.tex` is **generated** — do not edit it by hand.  The source of
truth is `paper/draft.md` (Chinese Markdown).  Regenerate with:

```powershell
# from the repository root
.\.venv\Scripts\python.exe -m course_eco_service.export.latex
```

The generator writes `paper/latex/main.tex`, prints a short report (headings,
tables, figures, validation) and exits non-zero if the generated file has
unbalanced braces or unbalanced environments.

Both artefacts can be rebuilt together:

```powershell
.\.venv\Scripts\python.exe -m course_eco_service.export.build          # LaTeX + slides
.\.venv\Scripts\python.exe -m course_eco_service.export.build --slides # slides only
.\.venv\Scripts\python.exe -m course_eco_service.export.build --check   # validate only
```

Useful flags:

| flag | effect |
|---|---|
| `--draft PATH` | convert a different Markdown source |
| `--out PATH` | write the `.tex` somewhere else |
| `--check-only` | validate without writing the file |
| `--figure-map PATH` | use a different figure sidecar (default `paper/latex/figures.md`) |

## Toolchain

* **Required:** XeLaTeX (ctex needs it) — `xelatex main.tex` **twice** (once
  for the document, once to resolve `\ref`/`\label`).
* **Packages** (all present in a normal TeX Live / MiKTeX install):
  `ctex`, `geometry`, `booktabs`, `longtable`, `graphicx`, `amsmath`,
  `caption`, `enumitem`, `hyperref`.
* **On this machine:** TeX **was found** — MiKTeX at
  `C:\Users\30922\AppData\Local\Programs\MiKTeX\miktex\bin\x64\`
  (`xelatex.exe`, `pdflatex.exe`, `latexmk.exe`).  Nothing was installed; the
  probe was read-only (`where xelatex`).
* **Compile result:** the document compiles cleanly with
  `xelatex -interaction=nonstopmode -halt-on-error main.tex` →
  `Output written on main.pdf (21 pages)`, no `!` errors and **no**
  "Missing character" warnings.  `main.pdf` in this folder is the last
  successful build.

```powershell
cd paper\latex
xelatex -interaction=nonstopmode -halt-on-error main.tex
xelatex -interaction=nonstopmode -halt-on-error main.tex   # second pass
```

## Figures

`paper/draft.md` refers to figures in prose ("图 1（左）…") rather than with
Markdown image syntax, so the figures are attached through a **sidecar file**,
`paper/latex/figures.md`, with one line per figure:

```
图 1 | figures/fig1_ladder_structure | caption text… | after:图 1 左
```

`label | image path | caption | anchor` — the anchor is the paragraph text
after which the float is inserted; figures whose anchor never matches are
appended in a trailing `附图` section.  The generator prefers `.pdf`, then
`.svg`, then `.png`; `graphicx` can only embed `.pdf`/`.png`, so a `.svg` is
skipped and the `.png` fallback is used.  A missing file produces a framed
"图示缺失" placeholder instead of a broken build.

## Known conversion limitations

* Indented plain-notation formulas (e.g. `NPV = Σ …`) are emitted as
  `verbatim` blocks — they are readable but are *not* typeset as real math.
  Only `$…$` / `$$…$$` spans that already look like LaTeX math are passed
  through untouched.
* A bare `$` is ambiguous between "currency" and "math".  The generator uses a
  heuristic (short span, no CJK, not followed by a digit); spans that fail the
  test are escaped as `\$`, so `US$2010/tCO₂` renders correctly.
* Unicode super/subscript digits (`10¹³`, `tCO₂`) become
  `\textsuperscript{}` / `\textsubscript{}`; `∈ ∉ ∅ ⊆ ⊂ ≠ ∝` become
  `\ensuremath{…}` and `①`–`⑳` become `\textcircled{}`, because the Latin
  main font has no glyphs for them.
* The main/mono fonts are chosen with `\IfFontExistsTF` (Times New Roman →
  DejaVu Serif → Liberation Serif; Consolas → DejaVu Sans Mono → Liberation
  Mono).  Latin Modern alone lacks Greek letters and several math symbols.
* Tables with **six or more columns** are wrapped in `\resizebox{\textwidth}{!}`;
  their caption is only "表 N" — the Markdown table has no caption row.
* Markdown tables that contain `|` inside a cell are not supported (the
  column split is naive).
* Footnotes, definition lists, HTML tags and setext headings (`===` underline)
  are not converted; raw HTML is escaped and printed as text.
* Horizontal rules become `\medskip`; block quotes become `quote`; lists become
  `itemize` / `enumerate`.
* Headings deeper than level 3 are mapped onto `\paragraph` / `\subparagraph`.
