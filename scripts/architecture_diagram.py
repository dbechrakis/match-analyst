"""Draw the component diagram used in the report: docs/figures/architecture.png."""
from pathlib import Path

from matplotlib.figure import Figure
from matplotlib.patches import FancyBboxPatch

OUT = Path("docs/figures/architecture.png")
EDGE = "#333333"
FILL = {"ext": "#f3f0e8", "infra": "#e8eef6", "app": "#eaf4ea", "core": "#fdf3e1", "llm": "#f6e9ef", "data": "#efefef"}


def box(ax, x, y, w, h, text, kind, dashed=False, size=9.5, bold_first=True):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.03,rounding_size=0.12",
                                facecolor=FILL[kind], edgecolor=EDGE, linewidth=1.2,
                                linestyle="--" if dashed else "-"))
    lines = text.split("\n")
    if bold_first:
        ax.text(x + w / 2, y + h / 2 + 0.17 * (len(lines) - 1), lines[0], ha="center", va="center",
                fontsize=size, fontweight="bold")
        rest = "\n".join(lines[1:])
        if rest:
            ax.text(x + w / 2, y + h / 2 - 0.2, rest, ha="center", va="center", fontsize=size - 1.5,
                    linespacing=1.3)
    else:
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size)


def arrow(ax, start, end, label=None, dashed=False, offset=(0.08, 0.08)):
    ax.annotate("", xy=end, xytext=start,
                arrowprops={"arrowstyle": "-|>", "lw": 1.3, "color": EDGE,
                            "linestyle": "--" if dashed else "-", "mutation_scale": 12})
    if label:
        ax.text((start[0] + end[0]) / 2 + offset[0], (start[1] + end[1]) / 2 + offset[1], label,
                fontsize=7.5, color="#444444")


def main():
    fig = Figure(figsize=(14, 8.4))
    ax = fig.subplots()
    ax.set_xlim(0, 16)
    ax.set_ylim(0.4, 10)
    ax.axis("off")

    # containers
    ax.add_patch(FancyBboxPatch((6.6, 1.0), 6.2, 8.5, boxstyle="round,pad=0.05,rounding_size=0.2",
                                facecolor="white", edgecolor="#7a9a7a", linewidth=1.5))
    ax.text(6.8, 9.2, "app container: Streamlit, non-root, read-only", fontsize=9, color="#4a6a4a",
            fontweight="bold")

    box(ax, 0.3, 7.5, 2.5, 1.6, "Analyst / scout\nbrowser; also the\nhuman reviewer", "ext")
    box(ax, 3.4, 7.5, 2.6, 1.6, "nginx :8080\nreverse proxy, rate limit,\nsecurity headers", "infra")
    box(ax, 3.4, 5.4, 2.6, 1.3, "Approved report\nMarkdown download", "ext")

    box(ax, 7.0, 7.6, 5.4, 1.2, "UI  app/main.py\nmatch picker, charts, draft editor, approval and export", "app")
    box(ax, 7.0, 6.1, 2.5, 1.1, "Input validation\nvalidation.py", "app")
    box(ax, 9.9, 6.1, 2.5, 1.1, "Grounding check\ngrounding.py", "app")
    box(ax, 7.0, 4.6, 2.5, 1.1, "Prompt builder\nreport.py", "app")
    box(ax, 9.9, 4.6, 2.5, 1.1, "LLM client\nllm_client.py (streaming)", "app")
    box(ax, 7.0, 1.4, 5.4, 2.6,
        "core/  (pure Python, no LLM)\ndata.py: load parquet\nxg_model.py: logistic regression xG\n"
        "match_stats.py: facts (score, shots, xG, passes, players)\ncharts.py: shot map, xG timeline", "core")

    box(ax, 13.4, 6.4, 2.4, 1.2, "Groq API\noptional cloud provider", "llm", dashed=True)
    box(ax, 13.4, 4.4, 2.4, 1.6, "llm container\nllama.cpp server\nQwen3-4B-Instruct-2507\nQ4_K_M, SHA-256 pinned", "llm")
    box(ax, 13.4, 2.9, 2.4, 1.1, "xg_model.joblib\n+ metrics.json", "data")
    box(ax, 13.4, 1.4, 2.4, 1.2, "Wyscout parquet\nCC BY 4.0", "data")

    arrow(ax, (2.8, 8.3), (3.4, 8.3), "HTTP")
    arrow(ax, (6.0, 8.3), (7.0, 8.2), "proxy")
    arrow(ax, (7.0, 7.75), (6.0, 6.3), "after approval", offset=(-0.55, 0.15))
    arrow(ax, (8.25, 7.6), (8.25, 7.2), "question")
    arrow(ax, (8.25, 6.1), (8.25, 5.7))
    arrow(ax, (8.25, 4.0), (8.25, 4.6), "facts text", offset=(0.1, -0.05))
    arrow(ax, (9.5, 5.15), (9.9, 5.15))
    arrow(ax, (12.4, 5.15), (13.4, 5.2), "local")
    arrow(ax, (12.4, 5.5), (13.4, 6.8), "or", dashed=True)
    arrow(ax, (11.15, 5.7), (11.15, 6.1), "text")
    arrow(ax, (11.15, 7.2), (11.15, 7.6), "pass / warn")
    arrow(ax, (13.4, 3.45), (12.4, 3.45))
    arrow(ax, (13.4, 2.0), (12.4, 2.0))

    ax.text(0.3, 0.6, "Code computes every number, the LLM only explains them, the grounding check compares "
            "the text with the facts, and a human approves before export.  Dashed = optional.",
            fontsize=9, style="italic", color="#444444")
    ax.set_title("AI Match Analyst: components and data flow", fontsize=13, fontweight="bold")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, dpi=160, bbox_inches="tight")
    print(f"saved {OUT}")


if __name__ == "__main__":
    main()
