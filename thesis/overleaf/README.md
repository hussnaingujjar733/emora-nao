# Provisional Overleaf project (not an ESILV-approved template)

This folder is a generic Overleaf-ready layout for the manuscript in `../THESIS_DRAFT.md`. The ESILV-specific thesis handbook or supervisor template was not available to verify in this environment. Confirm margins, title-page fields, citation style, language, declaration pages and submission rules with ESILV before using this for final submission.

## Import

1. Import the repository into Overleaf, or upload this folder's files as a project.
2. Set `thesis/overleaf/main.tex` as the main document.
3. Select **XeLaTeX** as the compiler.
4. Compile. The project uses the `markdown` LaTeX package to render the generated body.

## Refresh the Overleaf body

`THESIS_DRAFT.md` is the source of truth. After editing it, regenerate `THESIS_BODY.md` from the repository root:

```bash
python3 thesis/overleaf/prepare_overleaf.py
```

The output is a presentation copy with title-page metadata removed and Markdown heading levels mapped to report chapters/sections. Keep both the Markdown source and generated body in sync.

The bibliography is currently numbered in the manuscript rather than managed through BibTeX/Biber. Change the citation style only after checking ESILV's current requirements.
