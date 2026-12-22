"""Reference placement and control flow. No SLAM estimates or field geometry."""

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle

from shady.learning.crosswalk import ROOT, SITE

OUT = ROOT / "reports/energy/figures"
OUT.mkdir(parents=True, exist_ok=True)
plt.rcParams.update(
    {"text.color": "#0f172a", "axes.labelcolor": "#475569", "axes.edgecolor": "#94a3b8"}
)
fig, ax = plt.subplots(figsize=(10, 6), layout="constrained")
for key, color in zip(
    [
        "road",
        "side_road",
        "sidewalk",
        "crosswalk",
        "ramp",
        "waiting",
        "route",
        "canopy",
    ],
    [
        "#64748b",
        "#64748b",
        "#e2e8f0",
        "#cbd5e1",
        "#bccbdd",
        "#c6d2df",
        "#f1f5f9",
        "#93bbf4",
    ],
):
    x, y, w, h = SITE[key]
    ax.add_patch(Rectangle((x, y), w, h, color=color))
    if key in ["crosswalk", "ramp", "canopy"]:
        ax.text(x + w / 2, y + h / 2, key.title(), ha="center", va="center")
    elif key == "road":
        ax.text(x + w * 0.18, y + h / 2, "Road", color="white")
x, y, w, h = SITE["route"]
ax.plot(
    [x + w / 16, x + w / 16 + w * 5 / 6],
    [y + h / 2] * 2,
    "o--",
    color="#2563eb",
    label="Proposed survey on clear route",
)
ax.scatter(*SITE["signal"], color="#0f172a", marker="s", label="Signal")
x, y, w, h = SITE["waiting"]
ax.annotate(
    "Waiting area",
    xy=(x + 0.1, y + 0.12),
    xytext=(x - 2.6, y + 0.45),
    arrowprops={"arrowstyle": "->"},
)
x, y, w, h = SITE["scene"]
ax.set(
    xlim=(x, x + w),
    ylim=(y + h, y),
    aspect="equal",
    xlabel="Site X (m)",
    ylabel="Site Y (m)",
    title="Shelter placement   /   Reference geometry only · SLAM execution pending",
)
ax.legend(loc="upper left")
fig.savefig(OUT / "placement.png", dpi=160)
plt.close(fig)
fig, ax = plt.subplots(figsize=(13, 7.5), layout="constrained")
ax.set(xlim=(0, 13), ylim=(0, 8))
ax.axis("off")
ax.text(
    0.2,
    7.55,
    "SHADY 2.0    /    Predictive shelter control",
    fontsize=20,
    weight="bold",
)
ax.text(
    0.2,
    7.12,
    "Simulation only    ·    The signal informs a forecast. Independent safety has final authority.",
    fontsize=12,
    color="#475569",
)
rows = [
    ["Tracks + weather", "Waiting classifier", "Random Forest target"],
    ["Signal timing + history", "Demand smoothing", "Coverage + motion cost"],
    ["Manual preference", "Hold + inactivity timers", "AUTO / MANUAL selection"],
    ["Wind, fault, sweep", "Independent safety gate", "Approved target"],
    ["Rate-limited motion", "Simulated extension", "Coverage + travel logs"],
]
for i, row in enumerate(rows):
    y = 6.3 - 1.27 * i
    for j, title in enumerate(row):
        x = 0.2 + j * 4.38
        ax.add_patch(
            FancyBboxPatch(
                (x, y - 0.35),
                3.72,
                0.7,
                boxstyle="round,pad=.04,rounding_size=.08",
                fc="#dbeafe" if j == 2 else "#f1f5f9",
                ec="#bfcee3",
            )
        )
        ax.text(x + 1.86, y, title, fontsize=11, ha="center", va="center")


def arrow(a, b):
    ax.annotate(
        "", xy=b, xytext=a, arrowprops=dict(arrowstyle="-|>", color="#2563eb", lw=1.6)
    )


for i in [0, 1, 3, 4]:
    for j in [0, 1]:
        arrow((3.98 + j * 4.38, 6.3 - 1.27 * i), (4.52 + j * 4.38, 6.3 - 1.27 * i))
for i, j, k in [(0, 2, 2), (1, 2, 1), (2, 2, 1), (3, 2, 0)]:
    y = 6.3 - i * 1.27
    if j == k:
        arrow((2.06 + j * 4.38, y - 0.4), (2.06 + k * 4.38, y - 0.86))
    else:
        ax.plot(
            [2.06 + j * 4.38, 2.06 + j * 4.38, 2.06 + k * 4.38],
            [y - 0.4, y - 0.63, y - 0.63],
            color="#2563eb",
            lw=1.6,
        )
        arrow((2.06 + k * 4.38, y - 0.63), (2.06 + k * 4.38, y - 0.86))
arrow((8.36, 3.76), (8.9, 3.76))
ax.plot([2.06, 2.06, 10.82], [4.16, 4.30, 4.30], color="#64748b", ls="--")
arrow((10.82, 4.30), (10.82, 4.15))
ax.text(
    0.2,
    0.27,
    "Feedback is stored separately for retraining. Physical actuator position is unknown.",
    fontsize=11,
    color="#475569",
)
fig.savefig(OUT / "architecture.png", dpi=170)
