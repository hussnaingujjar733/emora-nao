"""Prepare the Markdown body consumed by the provisional Overleaf project."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "THESIS_DRAFT.md"
OUTPUT = Path(__file__).with_name("THESIS_BODY.md")


def prepare_body(source: str) -> str:
    lines = source.splitlines()
    try:
        start = lines.index("## Abstract")
    except ValueError as error:
        raise ValueError("Could not find the Abstract section in THESIS_DRAFT.md") from error

    body = []
    for line in lines[start:]:
        heading = re.match(r"^(#{2,3})\s+(.+)$", line)
        if heading:
            level, title = len(heading.group(1)), heading.group(2)
            title = re.sub(r"^\d+(?:\.\d+)*\.?\s+", "", title)
            output_level = "#" if level == 2 else "##"
            line = f"{output_level} {title}"
        body.append(line)
    return "\n".join(body).rstrip() + "\n"


def main() -> None:
    OUTPUT.write_text(prepare_body(SOURCE.read_text(encoding="utf-8")), encoding="utf-8")
    print(f"Prepared {OUTPUT}")


if __name__ == "__main__":
    main()
