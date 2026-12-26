# Overleaf project

The project contains an A4 thesis layout for **EMORA-NAO 2.0 — LLM-Assisted Emotional Expression on a Simulated NAO**. It uses a generic academic layout. The cover contains the project title and thesis type. Official institutional formatting should be applied if required by the submission portal.

## Open in Overleaf

Upload the project ZIP with `main.tex`, `THESIS_BODY.tex`, and the `figures/` directory at its root. If working from this repository, copy those files from `thesis/overleaf/` into a new project. Set **main.tex** as the main document and recompile. Both the default **pdfLaTeX** and **XeLaTeX** work. The generated body and figures are included, so the Overleaf build only needs LaTeX. The ZIP also includes the companion `references.bib` for direct use in citation managers or another Overleaf project. The compiled thesis takes its numbered reference list from the generated body.

## Build and update locally

From the repository root, edit `thesis/THESIS_DRAFT.md`, then run:

```bash
python3 thesis/overleaf/prepare_overleaf.py
cd thesis/overleaf
latexmk -xelatex -interaction=nonstopmode -halt-on-error main.tex
```

The first command requires Pandoc. To regenerate the figures from the archived paired evaluation, run `python3 thesis/overleaf/render_figures.py` from the repository root with Matplotlib and Graphviz installed. The manuscript is the canonical text. The generated LaTeX body is kept in sync for portable compilation.
