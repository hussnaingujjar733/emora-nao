"""Convert the canonical thesis manuscript into a portable LaTeX body."""

import re
import subprocess
from pathlib import Path


HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "THESIS_DRAFT.md"
OUTPUT = HERE / "THESIS_BODY.tex"


def latex(markdown: str) -> str:
    return subprocess.run(
        ["pandoc", "--from=markdown+autolink_bare_uris", "--to=latex", "--top-level-division=chapter"],
        input=markdown, text=True, check=True, stdout=subprocess.PIPE,
    ).stdout.strip()


def prepare_body(source: str) -> str:
    _, abstract_heading, introduction = source.partition("## Abstract\n")
    if not abstract_heading:
        raise ValueError("The manuscript has no Abstract section.")
    abstract, introduction_heading, chapters = introduction.partition("## 1. Introduction\n")
    if not introduction_heading or not abstract.strip():
        raise ValueError("The manuscript needs an abstract and an introduction.")

    chapters = "## 1. Introduction\n" + chapters
    chapters = re.sub(r"^(#{2,3})\s+\d+(?:\.\d+)*\.?\s+", r"\1 ", chapters, flags=re.MULTILINE)
    chapters = re.sub(r"^(#{2,3}) ", lambda match: match[1][1:] + " ", chapters, flags=re.MULTILINE)
    chapters = chapters.replace("# References\n", "# References {.unnumbered}\n")
    body, appendix_heading, appendices = chapters.partition("# Appendix A.")
    if not appendix_heading:
        raise ValueError("The manuscript needs a reproducibility appendix.")
    appendices = re.sub(r"^# Appendix [A-Z]\.\s+", "# ", appendix_heading + appendices, flags=re.MULTILINE)
    body = body.replace("](overleaf/figures/", "](figures/")
    return "\n\n".join((
        "% Generated from thesis/THESIS_DRAFT.md by prepare_overleaf.py.",
        "\\chapter*{Abstract}\n\\addcontentsline{toc}{chapter}{Abstract}",
        latex(abstract),
        "\\tableofcontents\n\\clearpage\n\\pagenumbering{arabic}",
        latex(body),
        "\\appendix",
        latex(appendices),
    )) + "\n"


def main() -> None:
    OUTPUT.write_text(prepare_body(SOURCE.read_text(encoding="utf-8")), encoding="utf-8")
    print(f"Prepared {OUTPUT}")


if __name__ == "__main__":
    main()
