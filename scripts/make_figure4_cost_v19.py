#!/usr/bin/env python3
"""Build Figure 4 and S12 source data from the two combined-scope tables."""
import json
from paths import TABLES, RENDERED as FIGURES, QC, set_plot_environment

set_plot_environment()
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.container import BarContainer
from matplotlib.font_manager import findfont
from matplotlib.lines import Line2D
from matplotlib.ticker import StrMethodFormatter
import numpy as np
import pandas as pd

COLORS = ["#2a78d6", "#c69200", "#007967", "#eb6834", "#e87ba4", "#8a2f9e"]
YEARS = range(2014, 2025)
CLASS_LABELS = {"LEP": "LEP overall", "DNG0.5": "DNG 0.5 mg", "DNG1": "DNG 1 mg"}
# Ingredient × regimen identifies a formulation even when the ingredient is shared.
FORMULATIONS = {
    ("NET/EE 0.035", "cyclic"): "NET/EE higher-dose estrogen (cyclic)",
    ("NET/EE 0.02", "cyclic"): "NET/EE lower-dose estrogen (cyclic)",
    ("DRSP/EE", "cyclic"): "DRSP/EE cyclic",
    ("DRSP/EE", "flexible"): "DRSP/EE flexible extended (Yaz Flex)",
    ("LNG/EE", "cyclic_or_extended"): "LNG/EE cyclic or extended",
    ("E4/DRSP", "cyclic"): "E4/DRSP cyclic",
}
GROUP_KEYS = ["class", "ingredient", "regimen"]
VALUES = ["person_months", "copay_30pct", "originator_copay_30pct",
          "generic_copay_30pct", "generic_share"]
Y_LABEL = "Estimated drug copayment\nper treatment-month (JPY)"


def build_table():
    labels = {(cls, "all", "all"): name for cls, name in CLASS_LABELS.items()}
    labels.update({("LEP", *key): name for key, name in FORMULATIONS.items()})
    keys = ["year", *GROUP_KEYS]
    grid = pd.DataFrame([(year, *key, name) for year in YEARS
                         for key, name in labels.items()], columns=[*keys, "category_en"])
    for filename, columns in [("t4_cost.csv", VALUES[:-1]),
                              ("t3_generic_share.csv", ["generic_share"])]:
        source = pd.read_csv(TABLES / filename)
        combined = source.loc[source.scope.eq("combined"), keys + columns]
        grid = grid.merge(combined, on=keys, how="left", validate="one_to_one")
    return grid


def panel_title(ax, letter, title):
    ax.set_title(f"{letter}   {title}", loc="left", fontweight="bold", fontsize=11, pad=7)


def draw_classes(fig, grid, table):
    panels = {}
    for i, (cls, label) in enumerate(CLASS_LABELS.items()):
        panel = "ABC"[i]
        ax = fig.add_subplot(grid[0, i])
        band = fig.add_subplot(grid[1, i], sharex=ax)
        panels[panel], panels[panel + "′"] = ax, band
        z = table.loc[table.category_en.eq(label)]
        styles = [
            ("Class average", "copay_30pct", COLORS[0], "-", "o", 2.9),
            ("Originator", "originator_copay_30pct", "#4d4d4d", "-", "s", 1.05),
            ("Generic", "generic_copay_30pct", "#8c8c8c", "--", "^", 1.15),
        ]
        for name, field, color, line, marker, width in styles:
            ax.plot(z.year, z[field], label=name, color=color, ls=line, marker=marker,
                    lw=width, ms=5.2 if name == "Class average" else 3.4)
        hi = 8500 if cls == "DNG1" else 3000
        step = 2000 if cls == "DNG1" else 1000
        ax.set(ylim=(0, hi), yticks=range(0, hi + 1, step))
        first_year = int(z.loc[z.copay_30pct.notna(), "year"].min())
        band.set(xlim=(first_year - .55, 2024.55), ylim=(0, 100), yticks=[0, 50, 100],
                 xticks=[first_year, (first_year + 2024) // 2, 2024])
        band.set_xticks(range(first_year, 2025), minor=True)
        ax.tick_params(axis="x", which="both", labelbottom=False)
        observed = z.dropna(subset=["generic_share"])
        band.bar(observed.year, 100 * observed.generic_share, width=.72,
                 color="#586d80", label="Generic share (%)")
        if i == 0:
            ax.set_ylabel(Y_LABEL)
            band.set_ylabel("Generic\nshare (%)")
        panel_title(ax, panel, "LEP" if cls == "LEP" else label)
    fig.legend(*panels["A"].get_legend_handles_labels(), loc="upper center",
               bbox_to_anchor=(.53, .998), frameon=False, ncol=3, handlelength=2.3)
    return panels


def draw_formulations(fig, ax, table):
    markers = ["o", "^", "s", "D", "v", "P"]
    handles = []
    for i, name in enumerate(FORMULATIONS.values()):
        z = table.loc[table.category_en.eq(name)]
        # The larger filled circle behind the small triangle keeps both NET/EE
        # series visible at their true coordinates in the later fiscal years.
        line, = ax.plot(z.year, z.copay_30pct, label=name, color=COLORS[i],
                        marker=markers[i], ms=[6.6, 4.8, 3.2, 4, 4.5, 7][i],
                        ls="none" if z.copay_30pct.count() == 1 else "-",
                        lw=1.6)
        handles.append(line)
        positive = z.loc[z.generic_share.gt(0)]
        if not positive.empty:
            first = positive.loc[positive.year.idxmin()]
            ax.plot(first.year, first.copay_30pct, ls="none", marker="o", ms=8,
                    mfc="white", mec=COLORS[i], mew=1.8, zorder=5,
                    label=f"Generic entry | {name}")
    panel_title(ax, "D", "LEP formulations")
    entry_key = Line2D([], [], ls="none", marker="o", ms=7, mfc="white",
                       mec="#404040", mew=1.5, label="Generic entry")
    ax.legend(handles=[entry_key], loc="lower right", bbox_to_anchor=(1, 1.007),
              borderaxespad=0, frameon=False, fontsize=9, handlelength=1)
    ax.set(xlabel="Fiscal year", ylabel=Y_LABEL, ylim=(0, 2500),
           yticks=range(0, 2501, 500), xlim=(2013.7, 2024.3), xticks=list(YEARS))
    # Keep the source-series keys stable for t15 and artist checks.
    labels = ["Flexible DRSP/EE" if line.get_label() == FORMULATIONS[("DRSP/EE", "flexible")]
              else line.get_label() for line in handles]
    fig.legend(handles=handles, labels=labels, loc="lower center", bbox_to_anchor=(.52, .01),
               ncol=2, frameon=False, fontsize=9, columnspacing=1.6, handlelength=2,
               borderaxespad=0, borderpad=.1)


def artist_records(panels):
    records = []
    for panel, ax in panels.items():
        for line in ax.lines:
            xy = line.get_xydata()
            xy = xy[np.isfinite(xy).all(axis=1)]
            records.append(dict(panel=panel, series=line.get_label(),
                                x=xy[:, 0].tolist(), y=xy[:, 1].tolist()))
        for bars in ax.containers:
            if not isinstance(bars, BarContainer):
                raise TypeError(f"Unexpected artist in {panel}: {type(bars)}")
            records.append(dict(panel=panel, series=bars.get_label(),
                                x=[r.get_x() + r.get_width() / 2 for r in bars],
                                y=[r.get_height() for r in bars]))
    return records


def main():
    findfont("Arial", fallback_to_default=False)
    plt.rcParams.update({"font.family": "Arial", "font.size": 10, "pdf.fonttype": 42,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "text.color": "#252525", "axes.labelcolor": "#252525",
                         "xtick.color": "#252525", "ytick.color": "#252525"})
    table = build_table()
    fig = plt.figure(figsize=(17 / 2.54, 22 / 2.54))
    grid = fig.add_gridspec(2, 3, left=.139, right=.969, top=.917, bottom=.612,
                            wspace=.41, hspace=.16, height_ratios=[3.2, 1])
    panels = draw_classes(fig, grid, table)
    bottom = fig.add_axes([.139, .132, .830, .395])
    draw_formulations(fig, bottom, table)
    panels["D"] = bottom
    for ax in panels.values():
        ax.set_axisbelow(True)
        ax.grid(axis="y", color="#e6e6e6", lw=.6)
        ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
        ax.tick_params(labelsize=8.5, length=3)
    fig.canvas.draw()
    records = artist_records(panels)
    for ext in ("png", "pdf", "tif"):
        options = {"pil_kwargs": {"compression": "tiff_lzw"}} if ext == "tif" else {}
        fig.savefig(FIGURES / f"fig4_cost_v19.{ext}", dpi=300, **options)
    plt.close(fig)
    (QC / "fig4_cost_v19_plotted_values.json").write_text(
        json.dumps(records, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
        encoding="utf-8")
    table.to_csv(TABLES / "t15_formulation_copay_v19.csv", index=False, lineterminator="\n")
    print(f"Created three figure formats, {len(records)} artist series and {len(table)} table rows.")


if __name__ == "__main__":
    main()
