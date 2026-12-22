"""Reference geometry, independent of actual robot data."""

import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from world import ROOT, SITE, X0, Y0, LENGTH, BOXES


def reference():
    fig, ax = plt.subplots(figsize=(10, 7), layout="constrained")
    for name, color in zip(
        (
            "sidewalk",
            "road",
            "side_road",
            "crosswalk",
            "ramp",
            "route",
            "waiting",
            "canopy",
        ),
        (
            "#eeeae0",
            "#41505a",
            "#41505a",
            "#ced6d9",
            "#ffc967",
            "#bcdecf",
            "#f5b870",
            "#0b8175",
        ),
    ):
        x, y, w, h = SITE[name]
        ax.add_patch(Rectangle((x, y), w, h, facecolor=color))
        if name not in ("sidewalk", "side_road", "waiting", "route"):
            ax.text(
                x + w * (0.22 if name == "road" else 0.5),
                y + h / 2,
                ("Canopy\n" + str(w) + " × " + str(h) + " m")
                if name == "canopy"
                else name.title(),
                ha="center",
                va="center",
                color="white" if name in ("road", "canopy") else "#15342e",
            )
    wx, wy, ww, wh = SITE["waiting"]
    ax.annotate(
        "Waiting area",
        xy=(wx + 0.06, wy + 0.18),
        xytext=(wx - 2.4, wy + 0.5),
        arrowprops=dict(arrowstyle="->", color="#805104"),
        color="#805104",
    )
    ax.text(
        SITE["signal"][0] + 0.2, SITE["signal"][1], "Signal", va="center", fontsize=9
    )
    for x, y, w, h in BOXES:
        ax.add_patch(Rectangle((x + X0 - w / 2, Y0 - y - h / 2), w, h, color="#273436"))
    ax.plot(
        [X0, X0 + LENGTH],
        [Y0, Y0],
        "o--",
        color="#276474",
        label="Planned survey on through route",
    )
    ax.set(
        xlim=(0, SITE["scene"][2]),
        ylim=(SITE["scene"][3], 0),
        aspect="equal",
        xlabel="Site X (m)",
        ylabel="Site Y (m)",
        title="Crosswalk shelter  /  Reference geometry and planned survey",
    )
    ax.legend(loc="upper left")
    fig.savefig(ROOT / "reports/crosswalk/diagrams/site.png", dpi=160)


if __name__ == "__main__":
    reference()
