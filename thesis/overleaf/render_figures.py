"""Render the architecture and the paired benchmark figures."""

import json
import subprocess
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator


ROOT = Path(__file__).resolve().parent
FIGURES = ROOT / "figures"
RESULTS = ROOT.parent / "results"


def architecture() -> None:
    diagram = r'''
    digraph EMORA {
      graph [bgcolor="white", rankdir=TB, pad=0.16, nodesep=0.30, ranksep=0.32];
      node [shape=box, style="rounded,filled", fontname="DejaVu Sans", fontsize=12,
            color="#9CAFC0", fillcolor="#EFF4F8", margin="0.16,0.10"];
      edge [color="#456078", arrowsize=0.65];
      {rank=same; text; mic; camera;}
      text [label="Typed dialogue"];
      mic [label="Microphone\nOptional recording"];
      camera [label="Camera\nOptional browser-local analysis"];
      transcription [label="Server transcription\nText and voice energy"];
      cue [label="Derived visual cue and score"];
      model [label="Local LLM and affect policy\nProvisional interpretation, reply and clarification"];
      gesture [label="Reviewed expression-to-gesture mapping", fillcolor="#DFF1EE", color="#4C887F"];
      webots [label="Webots NAO V5\nController acknowledgement", fillcolor="#DFF1EE", color="#4C887F"];
      events [label="SQLite events\nSelection, completion and timing"];
      mic -> transcription -> model;
      camera -> cue -> model;
      text -> model;
      model -> gesture -> webots -> events;
      gesture -> events [style=dashed];
    }
    '''
    subprocess.run(
        ["dot", "-Tpng", "-Gdpi=230", "-o", str(FIGURES / "architecture.png")],
        input=diagram, text=True, check=True,
    )


def paired_expressions() -> None:
    def delivered(name: str) -> Counter:
        report = json.loads((RESULTS / f"nao-expression-paired-{name}.json").read_text(encoding="utf-8"))
        return Counter(
            row["expected_expression"] for row in report["observations"]
            if row["webots_outcome"] == "completed" and row["completed_gesture"] == row["expected_gesture"]
        )

    baseline = delivered("baseline")
    revised = delivered("revised")
    expressions = ["neutral", "joy", "concern", "surprise", "excitement"]
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11})
    fig, axis = plt.subplots(figsize=(7.1, 3.65), layout="constrained")
    for results, offset, label, colour in (
        (baseline, -0.19, "Paired baseline", "#314B67"),
        (revised, 0.19, "Revised policy", "#198272"),
    ):
        bars = axis.bar([index + offset for index in range(len(expressions))],
                        [results[name] for name in expressions], 0.34, label=label, color=colour)
        axis.bar_label(bars, padding=3)
    axis.set_xticks(range(len(expressions)), [name.capitalize() for name in expressions])
    axis.set(ylim=(0, 9.5), ylabel="Correctly delivered (out of 8)")
    axis.yaxis.set_major_locator(MultipleLocator(2))
    axis.spines[["right", "top"]].set_visible(False)
    axis.set_axisbelow(True)
    axis.grid(axis="y", alpha=0.22)
    axis.legend(frameon=False, loc="upper center", ncols=2, bbox_to_anchor=(0.5, 1.15))
    fig.savefig(FIGURES / "paired-expressions.png", dpi=300)
    plt.close(fig)


if __name__ == "__main__":
    FIGURES.mkdir(exist_ok=True)
    architecture()
    paired_expressions()
