"""Plot the public comparison tables and the anonymous training leaf example."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import matplotlib

matplotlib.use("Agg")

from matplotlib import pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import numpy as np
import pandas as pd


WINDOWS = (0, 6, 12, 18, 24)
YEARS = ("2023", "2024", "2025")
PAIRS = (
    ("E_Strong", "D_Strong", "E_Strong - D_Strong", "#244F85", "o"),
    ("D_Strong", "B_Global_h025", "D_Strong - Global h=0.25", "#A34B19", "s"),
)
KEY = ["scope", "months", "method", "reference", "state"]
PAIR_COLUMNS = KEY + ["difference", "CI_low", "CI_high", "companies", "weeks", "years_scored", "bootstrap"]
STATES = ("D", "R", "S")
STATE_STYLE = {
    "D": ("Delisting (D)", "#3A785A"),
    "R": ("Recovery (R)", "#3969A5"),
    "S": ("No first event (S)", "#BA702C"),
}
CURVES = {
    "T": ("T (full direction)", "#596770", (0, (8, 4)), 1.55),
    "U_h": ("Global h=0.25", "#547D5D", (0, (5, 3)), 1.7),
    "B": ("B (frozen baseline)", "#25303A", "-", 2.25),
    "Canonical_ER": ("Canonical ER", "#175FA1", (0, (7, 2, 1, 2)), 2.0),
    "Canonical_Strict": ("Canonical strict", "#903623", (0, (1, 2)), 2.2),
}
SCALE = 1000
JOINT_AXIS = r"Joint IBS difference ($\times 10^{-3}$)"
NOTE_COLOR = "#505C66"
GRID_COLOR = "#D7DEE4"
ZERO_COLOR = "#78858F"
SVG_SALT = "fdrsf-action-er-public-figures-v1"


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _pairs(path):
    data = pd.read_csv(path, usecols=PAIR_COLUMNS, dtype={"scope": str, "years_scored": str})
    data = data.loc[data["bootstrap"].eq("fixed_model_paired_company")].set_index(KEY)
    _require(data.index.is_unique, "Duplicate rows in the fixed-model public comparison table.")
    return data


def _sample_rows(pairs, scope, window, states):
    groups = [
        [pairs.loc[(scope, window, method, reference, state)] for state in states]
        for method, reference, *_ in PAIRS
    ]
    samples = [row for rows in groups for row in rows]
    meta = ["companies", "weeks", "years_scored"]
    sample = samples[0][meta]
    _require(sample["companies"] > 0 and sample["weeks"] > 0, f"Empty sample for {scope}/{window}.")
    _require(all(row[meta].equals(sample) for row in samples), f"Mismatched samples for {scope}/{window}.")
    for row in samples:
        numbers = row[["difference", "CI_low", "CI_high"]].to_numpy(dtype=float)
        _require(np.isfinite(numbers).all() and numbers[1] <= numbers[2],
                 f"Nonfinite difference or invalid interval for {scope}/{window}.")
    return groups, sample


def _save(fig, target):
    fig.savefig(target.with_suffix(".png"), dpi=240, bbox_inches="tight", pad_inches=0.16)
    fig.savefig(target.with_suffix(".svg"), bbox_inches="tight", pad_inches=0.16,
                metadata={"Date": None})
    plt.close(fig)


def _joint_figure(pairs, target):
    fig, ax = plt.subplots(figsize=(8.8, 4.9))
    fig.subplots_adjust(left=0.24, right=0.96, bottom=0.25, top=0.82)
    labels, limited_windows = [], []
    expected_years = "/".join(YEARS)
    for i, months in enumerate(WINDOWS):
        values, sample = _sample_rows(pairs, "all", months, ("joint",))
        window = "Complete" if months == 0 else f"{months} months"
        labels.append(f"{window}\n{int(sample['companies'])} companies")
        if sample["years_scored"] != expected_years:
            limited_windows.append(f"{window} ({sample['years_scored']})")
        for offset, rows, style in zip((-0.14, 0.14), values, PAIRS, strict=True):
            row = rows[0]
            _, _, _, color, marker = style
            y = i + offset
            lower, upper, point = SCALE * row[["CI_low", "CI_high", "difference"]].to_numpy(dtype=float)
            ax.hlines(y, lower, upper, color=color, linewidth=1.8, zorder=3)
            ax.vlines([lower, upper], y - 0.052, y + 0.052, color=color, linewidth=1.25, zorder=3)
            ax.scatter(point, y, s=34, marker=marker, color=color, zorder=4,
                       edgecolor="white", linewidth=0.5)
    ax.set_yticks(range(len(WINDOWS)), labels)
    ax.set_ylim(len(WINDOWS) - 0.55, -0.55)
    ax.set_xlabel(JOINT_AXIS)
    ax.axvline(0, color=ZERO_COLOR, linewidth=1, zorder=1)
    ax.grid(axis="x", color=GRID_COLOR, linewidth=0.7)
    ax.tick_params(axis="y", length=0)
    ax.margins(x=0.09)
    ax.spines[["top", "right", "left"]].set_visible(False)
    handles = [
        Line2D([], [], color=color, marker=marker, label=label, linewidth=1.7, markersize=5)
        for _, _, label, color, marker in PAIRS
    ]
    fig.suptitle("Paired joint IBS differences by evaluation window", x=0.24, y=0.99,
                 ha="left", fontsize=15, fontweight="bold")
    ax.legend(handles=handles, loc="lower left", bbox_to_anchor=(0, 1.015), ncols=2,
              borderaxespad=0, frameon=False, handlelength=2.2)
    note = "95% fixed-model paired company bootstrap intervals. Negative favors the first method."
    if limited_windows:
        note += "\nMature deployment cohorts  " + "  |  ".join(limited_windows)
    fig.text(0.24, 0.043, note, color=NOTE_COLOR, va="bottom", fontsize=9)
    _save(fig, target)


def _state_figure(pairs, target):
    fig, axes = plt.subplots(2, 2, figsize=(9.3, 7.2), sharey=True)
    fig.subplots_adjust(left=0.12, right=0.97, bottom=0.17, top=0.85, wspace=0.18, hspace=0.50)
    y_extent = 0.0
    for window_index, window in enumerate((0, 18)):
        window_label = "Complete" if window == 0 else "18 months"
        years = [_sample_rows(pairs, year, window, (*STATES, "joint")) for year in YEARS]
        labels = [f"{year}\n{int(sample['companies'])} companies"
                  for year, (_, sample) in zip(YEARS, years, strict=True)]
        for pair_index, (_, _, label, _, _) in enumerate(PAIRS):
            ax = axes[window_index, pair_index]
            values = np.array([[row["difference"] for row in groups[pair_index]] for groups, _ in years])
            _require(np.equal(values[:, 0], 0).all(), "The plotted delisting IBS contribution is not zero.")
            _require(np.allclose(values[:, :3].sum(axis=1), values[:, 3], rtol=0, atol=1e-12),
                     f"State differences do not reconstruct joint IBS for {label}, {window_label}.")
            values *= SCALE
            x = np.arange(len(YEARS))
            pos, neg = np.zeros_like(x, dtype=float), np.zeros_like(x, dtype=float)
            for index, state in enumerate(STATES[1:], start=1):
                height = values[:, index]
                bottoms = np.where(height >= 0, pos, neg)
                ax.bar(x, height, bottom=bottoms, color=STATE_STYLE[state][1], width=0.50, zorder=3)
                pos += np.maximum(height, 0)
                neg += np.minimum(height, 0)
            y_extent = max(y_extent, float(pos.max()), float(-neg.min()))
            joint = values[:, 3]
            ax.axhline(0, color=ZERO_COLOR, linewidth=1, zorder=2)
            ax.scatter(x - 0.27, values[:, 0], color=STATE_STYLE["D"][1], marker="_",
                       linewidth=2.1, s=38, zorder=4)
            ax.scatter(x, joint, color="#202930", marker="D", linewidth=0.55, edgecolor="white",
                       s=33, zorder=5)
            ax.set_title(f"{label}\n{window_label}", loc="left", fontsize=11, fontweight="bold")
            ax.set_xticks(x, labels, fontsize=9)
            ax.set_xlim(-0.56, len(YEARS) - 0.44)
            ax.grid(axis="y", color=GRID_COLOR, linewidth=0.7)
            ax.tick_params(axis="x", length=0)
            ax.spines[["top", "right"]].set_visible(False)
    y_extent = y_extent * 1.13 if y_extent > 0 else 1
    axes[0, 0].set_ylim(-y_extent, y_extent)
    fig.suptitle("State contributions to joint prediction error differences", y=0.99,
                 fontsize=15, fontweight="bold")
    fig.supylabel(r"IBS difference ($\times 10^{-3}$)", x=0.04, fontsize=10)
    handles = [
        Line2D([], [], color=STATE_STYLE["D"][1], marker="_", linestyle="none",
               markeredgewidth=2, markersize=10, label=STATE_STYLE["D"][0]),
        *(Patch(facecolor=STATE_STYLE[state][1], label=STATE_STYLE[state][0]) for state in ("R", "S")),
        Line2D([], [], color="#202930", marker="D", linestyle="none", markersize=5, label="Joint total"),
    ]
    fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.54, 0.067),
               frameon=False, ncols=4, handlelength=1.25)
    fig.text(0.12, 0.048,
             "Negative favors the first method. Delisting differences are zero in every cell.",
             color=NOTE_COLOR, fontsize=9)
    _save(fig, target)


def _example_figure(path, target):
    columns = ["example", "curve", "elapsed_day", "S", "D", "R"]
    frame = pd.read_csv(path, usecols=columns)
    _require(frame["example"].eq("Example_01").all() and set(frame["curve"]) == set(CURVES),
             "Unexpected anonymous training curve example.")
    curves, days = {}, None
    for name in CURVES:
        points = frame.loc[frame["curve"].eq(name)].sort_values("elapsed_day")
        day = points["elapsed_day"].to_numpy()
        if days is None:
            days = day
        _require(
            days.size > 1 and np.array_equal(day, 30 * np.arange(days.size)) and np.array_equal(day, days),
            f"Anonymous example has inconsistent elapsed-day edges for {name}.",
        )
        curves[name] = points[["S", "D", "R"]].to_numpy()
    _require(all(np.isfinite(curve).all() for curve in curves.values()),
             "Anonymous example has a nonfinite probability.")
    sums = np.stack([values.sum(axis=1) for values in curves.values()])
    error = float(np.max(np.abs(sums - 1)))
    _require(error <= 1e-12, "Anonymous example curves do not sum to one.")

    fig, (ax, mass) = plt.subplots(2, 1, sharex=True, figsize=(8.8, 5.7),
                                   gridspec_kw={"height_ratios": (3.7, 1.2)})
    fig.subplots_adjust(left=0.13, right=0.96, bottom=0.13, top=0.78, hspace=0.21)
    handles = {}
    for name, (label, color, linestyle, width) in CURVES.items():
        handles[name], = ax.step(days, curves[name][:, 2], where="post", color=color,
                                 linestyle=linestyle, linewidth=width, label=label)
    ax.set_ylabel("Recovery CIF")
    ax.set_ylim(bottom=0)
    ax.set_xlim(days[0], days[-1])
    ax.grid(axis="y", color=GRID_COLOR, linewidth=0.7)

    mass.fill_between(days, sums.min(axis=0), sums.max(axis=0), step="post", color="#6285A2", alpha=0.4)
    mass.step(days, sums.mean(axis=0), where="post", color="#294963", linewidth=1.6)
    mass.set_yticks([0.995, 1.0, 1.005], ["0.995", "1.000", "1.005"])
    mass.set_ylim(0.9925, 1.0075)
    mass.set_ylabel("S + D + R")
    mass.set_xlabel("Days after weekly landmark")
    mass.grid(axis="y", color=GRID_COLOR, linewidth=0.7)
    mass.text(0.015, 0.85, f"Maximum deviation from 1 across the five curves  {error:.2g}",
              transform=mass.transAxes, color=NOTE_COLOR, fontsize=9)
    for axis in (ax, mass):
        axis.spines[["top", "right"]].set_visible(False)

    fig.suptitle("Example_01  |  Frozen training leaf", x=0.13, y=0.99, ha="left", fontsize=15,
                 fontweight="bold")
    legend_order = ("B", "T", "U_h", "Canonical_ER", "Canonical_Strict")
    ax.legend(handles=[handles[name] for name in legend_order], loc="lower left",
              bbox_to_anchor=(0, 1.015), ncols=3, borderaxespad=0, frameon=False, handlelength=2.6)
    _save(fig, target)


def run(run_root):
    """Build figures from the aggregate comparison and anonymous example files."""
    root = Path(run_root)
    compare = root / "compare"
    destination = compare / "figures"
    if destination.exists():
        raise FileExistsError(destination)
    pairs = _pairs(compare / "paired_comparisons.csv")
    example = root / "examples/results/case_curve.csv"
    with plt.rc_context({
        "font.family": "DejaVu Sans", "font.size": 10, "axes.labelcolor": "#25303A",
        "axes.edgecolor": "#A5B0B9", "xtick.color": "#25303A", "ytick.color": "#25303A",
        "svg.fonttype": "none", "svg.hashsalt": SVG_SALT,
    }), TemporaryDirectory(prefix=".figures-", dir=compare) as temporary:
        stage = Path(temporary) / "figures"
        stage.mkdir()
        _joint_figure(pairs, stage / "paired_joint_ibs")
        _state_figure(pairs, stage / "state_ibs_contributions")
        _example_figure(example, stage / "example_leaf_curves")
        stage.rename(destination)
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    print(run(parser.parse_args().run))
